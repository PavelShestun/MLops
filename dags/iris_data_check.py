"""DAG iris_data_check: каждый день сверять источник данных с версией DVC.

Если файл по URL изменился (md5 другой), задача падает — модель обучена уже не на том,
что лежит в источнике, и пора выпускать новую версию данных через DVC.

catchup=True: при включении DAG планировщик создаст запуски за все дни
от start_date до сегодня. У каждого своя логическая дата {{ ds }}, хотя выполняются
они в одну минуту.
"""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

DVC_MD5 = "013d0da08d6506664ce640459139176b"  # data/raw/iris.csv.dvc

with DAG(
    "iris_data_check",
    start_date=datetime(2026, 12, 17),
    schedule="@daily",  # каждый день в 00:00 UTC
    catchup=True,
    max_active_runs=1,  # пропущенные дни — по одному, а не все разом
    default_args={"retries": 2, "retry_delay": timedelta(seconds=10)},  # сеть бывает нестабильна
    tags=["iris", "data"],
):
    BashOperator(
        task_id="check_source",
        bash_command=(
            'md5=$(PYTHONPATH="$IRIS_HOME/src" "$IRIS_PYTHON" -c '
            '"import hashlib; from iris_mlops.download import URL, fetch; '
            'print(hashlib.md5(fetch(URL)).hexdigest())") && '
            'echo "{{ ds }}: md5 источника $md5, в DVC ' + DVC_MD5 + '" && '
            f'test "$md5" = "{DVC_MD5}"'
        ),
    )
