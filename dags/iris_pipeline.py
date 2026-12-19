"""DAG iris_pipeline: данные → стадии конвейера → проверка качества → выпуск версии модели.

Те же стадии, что в dvc.yaml, но порядок, повторы, история запусков и логи — у Airflow.
Каждый запуск работает в своём каталоге /tmp/iris-runs/<run_id>: запуски не мешают друг другу.
Между задачами по XCom передаются только маленькие значения (путь, md5, метрики),
сами файлы лежат в каталоге запуска.

Запуск с параметрами:
    docker exec iris-airflow-airflow-1 airflow dags trigger iris_pipeline \
        -c '{"model_version": "v4", "hidden": 4}'
"""

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import Param, dag, task

# md5 файла data/raw/iris.csv из data/raw/iris.csv.dvc — версия данных под контролем DVC
DVC_MD5 = "013d0da08d6506664ce640459139176b"

# Перейти в каталог запуска и вызвать Python проекта (не Airflow) с кодом из образа
IN_RUN = (
    "cd \"{{ ti.xcom_pull(task_ids='make_workdir') }}\" && "
    'PYTHONPATH="$IRIS_HOME/src" TRAIN_HIDDEN={{ params.hidden }} "$IRIS_PYTHON"'
)


@dag(
    dag_id="iris_pipeline",
    start_date=datetime(2026, 12, 1),
    schedule=None,  # запуск вручную: Trigger в интерфейсе или airflow dags trigger
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=10)},
    params={
        "model_version": Param(
            "", type="string", description="Имя новой версии (v4, v5…); пусто — только обучение"
        ),
        "hidden": Param(4, type="integer", minimum=1, description="Размер скрытого слоя"),
        "min_accuracy": Param(0.95, type="number", description="Порог accuracy для выпуска"),
    },
    tags=["iris", "mlops"],
)
def iris_pipeline():
    @task
    def make_workdir(run_id=None) -> str:
        """Каталог запуска с params.yaml; путь уходит в XCom остальным задачам."""
        run_dir = Path("/tmp/iris-runs") / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy("/opt/iris/params.yaml", run_dir / "params.yaml")
        return str(run_dir)

    # Последняя строка вывода BashOperator — его XCom: здесь md5 скачанного файла
    download = BashOperator(
        task_id="download",
        bash_command=IN_RUN + " -c 'from pathlib import Path; "
        "from iris_mlops.download import download_iris; "
        'print(download_iris(Path("data/raw/iris.csv")))\'',
    )

    @task
    def check_data(md5: str) -> None:
        """Данные из сети должны совпасть с версией DVC — иначе дальше не идём."""
        if md5 != DVC_MD5:
            raise ValueError(f"md5 {md5} не совпадает с версией DVC {DVC_MD5}")
        print(f"данные совпадают с версией DVC: {md5}")

    def stage(name: str) -> BashOperator:
        return BashOperator(task_id=name, bash_command=f"{IN_RUN} -m iris_mlops.stages.{name}")

    prepare, split, train, evaluate, export = (
        stage(name) for name in ("prepare", "split", "train", "evaluate", "export")
    )

    @task
    def read_metrics(workdir: str) -> dict:
        run_dir = Path(workdir)
        metrics = json.loads((run_dir / "metrics.json").read_text())
        parity = json.loads((run_dir / "parity.json").read_text())
        result = {**metrics, "onnx_parity": parity["passed"]}
        print(f"метрики: {result}")
        return result

    @task.branch
    def quality_gate(metrics: dict, params=None) -> str:
        """Выпускать ли версию: accuracy не ниже порога и ONNX совпал с PyTorch."""
        if metrics["accuracy"] >= params["min_accuracy"] and metrics["onnx_parity"]:
            return "publish"
        return "reject"

    # Версия неизменяема: повтор с тем же именем бесполезен, поэтому retries=0
    publish = BashOperator(
        task_id="publish",
        bash_command=f"{IN_RUN} -m iris_mlops.publish",
        env={"MODEL_VERSION": "{{ params.model_version }}"},
        append_env=True,  # к окружению контейнера (IRIS_PYTHON, MODEL_DIR), а не вместо него
        retries=0,
    )

    @task
    def reject(metrics: dict, params=None) -> None:
        print(f"версия не выпущена: accuracy {metrics['accuracy']} < {params['min_accuracy']}")

    workdir = make_workdir()
    workdir >> download
    check_data(download.output) >> prepare >> split >> train >> [evaluate, export]
    metrics = read_metrics(workdir)
    [evaluate, export] >> metrics
    quality_gate(metrics) >> [publish, reject(metrics)]


iris_pipeline()
