"""Стадия train: обучить IrisMLP с параметрами из params.yaml → models/model.pt.

Параметр можно переопределить переменной окружения TRAIN_<ИМЯ>, например TRAIN_HIDDEN=16.

Если задан MLFLOW_TRACKING_URI, обучение дополнительно записывается в MLflow.
"""

from pathlib import Path

from iris_mlops.dataset import env_overrides, load_params
from iris_mlops.model import save_model
from iris_mlops.tracking import log_train_run, tracking_uri
from iris_mlops.training import TrainConfig, fit, load_tensors

TRAIN = Path("data/split/train.csv")
MODEL = Path("models/model.pt")


def main() -> None:
    config = TrainConfig(**env_overrides(load_params("train"), "TRAIN_"))
    x, y = load_tensors(TRAIN)
    model, losses = fit(x, y, config)
    save_model(model, MODEL)
    print(f"train: {config}, loss {losses[0]:.3f} → {losses[-1]:.3f}")

    uri = tracking_uri()
    if uri is not None:
        run_id = log_train_run(uri, config, losses, TRAIN, MODEL)
        print(f"train: MLflow run {run_id}")


if __name__ == "__main__":
    main()
