"""Запись стадии train в MLflow. Включается переменной окружения MLFLOW_TRACKING_URI.

Без неё DVC-пайплайн работает как раньше и не требует сервера (тесты, CI).
"""

import hashlib
import os
import subprocess
from pathlib import Path

from iris_mlops.training import TrainConfig

EXPERIMENT = "iris-dvc"


def tracking_uri() -> str | None:
    return os.getenv("MLFLOW_TRACKING_URI") or None


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def git_commit() -> str:
    """Короткий хэш HEAD. В контейнере нет ни git, ни .git — хэш передают через GIT_COMMIT.

    Вне git-репозитория и без переменной — 'unknown'.
    """
    if commit := os.getenv("GIT_COMMIT"):
        return commit
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
        )
    except FileNotFoundError:  # git не установлен
        return "unknown"
    return result.stdout.strip() or "unknown"


def log_train_run(
    uri: str, config: TrainConfig, losses: list[float], data: Path, model: Path
) -> str:
    """Один run: параметры, история loss, теги происхождения и файл модели. Возвращает run_id."""
    import mlflow  # импорт медленный — только когда трекинг включён

    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(EXPERIMENT)
    # DVC сам задаёт DVC_EXP_NAME внутри `dvc exp run`; при обычном `dvc repro` её нет
    exp_name = os.getenv("DVC_EXP_NAME", "workspace")
    with mlflow.start_run(run_name=f"{exp_name}: lr={config.lr}, hidden={config.hidden}") as run:
        mlflow.log_params(vars(config))
        mlflow.set_tags(
            {"git_commit": git_commit(), "train_data_md5": md5(data), "dvc_exp": exp_name}
        )
        for epoch, loss in enumerate(losses):
            mlflow.log_metric("train_loss", loss, step=epoch)
        mlflow.log_artifact(str(model))
    return run.info.run_id
