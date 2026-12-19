"""Три обучения с разными гиперпараметрами, каждое — отдельный run в MLflow.

Данные берутся из результатов DVC-пайплайна (data/split/*.csv), поэтому
перед запуском нужен `dvc pull` или `dvc repro`.
"""

import os
from collections.abc import Callable
from pathlib import Path

import mlflow
import torch

from iris_mlops.model import IrisMLP
from iris_mlops.training import TrainConfig, evaluate_accuracy, fit, load_tensors

TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "iris"
TRAIN = Path("data/split/train.csv")
TEST = Path("data/split/test.csv")

RUNS = [
    TrainConfig(lr=0.01, epochs=100, hidden=16),
    TrainConfig(lr=0.1, epochs=100, hidden=32),
    TrainConfig(lr=0.001, epochs=100, hidden=16),
]

# Колбэк для артефактов: (модель, история loss, X_test, y_test) → None
LogOutputs = Callable[[IrisMLP, list[float], torch.Tensor, torch.Tensor], None]


def train_run(config: TrainConfig, log_outputs: LogOutputs | None = None) -> float:
    x_train, y_train = load_tensors(TRAIN)
    x_test, y_test = load_tensors(TEST)

    with mlflow.start_run(run_name=f"lr={config.lr}, hidden={config.hidden}"):
        mlflow.log_params(vars(config))
        mlflow.set_tag("data.train_rows", len(y_train))

        def on_epoch(epoch: int, loss: float) -> None:
            mlflow.log_metric("train_loss", loss, step=epoch)

        model, losses = fit(x_train, y_train, config, on_epoch=on_epoch)
        acc = evaluate_accuracy(model, x_test, y_test)
        mlflow.log_metric("test_accuracy", acc)
        if log_outputs is not None:
            log_outputs(model, losses, x_test, y_test)

    print(f"lr={config.lr}, hidden={config.hidden}: test accuracy = {acc:.4f}")
    return acc


def run_experiment(log_outputs: LogOutputs | None = None) -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)
    for config in RUNS:
        train_run(config, log_outputs=log_outputs)


if __name__ == "__main__":
    run_experiment()
