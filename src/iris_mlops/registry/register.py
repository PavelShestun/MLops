"""Обучить IrisMLP и зарегистрировать модель как новую версию iris-mlp.

uv run python -m iris_mlops.registry.register                         # параметры из params.yaml
uv run python -m iris_mlops.registry.register --lr 0.001 --hidden 4   # переопределить часть
"""

import argparse
import dataclasses
from pathlib import Path

import mlflow
import mlflow.pytorch

from iris_mlops.dataset import load_params
from iris_mlops.registry import MODEL_NAME, client
from iris_mlops.tracking import git_commit, md5
from iris_mlops.training import TrainConfig, evaluate_accuracy, fit, load_tensors

EXPERIMENT = "iris-registry"
TRAIN = Path("data/split/train.csv")
TEST = Path("data/split/test.csv")
# None — MLflow сам выясняет зависимости модели (в проекте uv это `uv export`);
# тесты подставляют короткий список, чтобы не тратить на это ~10 с на модель
PIP_REQUIREMENTS: list[str] | None = None


def register(config: TrainConfig) -> tuple[str, float]:
    """Обучить, залогировать run и модель, зарегистрировать версию. → (номер версии, accuracy)."""
    registry = client()
    x, y = load_tensors(TRAIN)
    x_test, y_test = load_tensors(TEST)
    model, _ = fit(x, y, config)
    accuracy = evaluate_accuracy(model, x_test, y_test)

    mlflow.set_tracking_uri(registry.tracking_uri)
    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"lr={config.lr}, hidden={config.hidden}"):
        mlflow.log_params(vars(config))
        mlflow.log_metric("test_accuracy", accuracy)
        mlflow.set_tags({"git_commit": git_commit(), "train_data_md5": md5(TRAIN)})
        info = mlflow.pytorch.log_model(
            model,
            name="model",
            registered_model_name=MODEL_NAME,
            input_example=x_test[:1].numpy(),  # форма (1, 4): одна строка, 4 признака
            serialization_format="pickle",
            pip_requirements=PIP_REQUIREMENTS,
        )

    version = str(info.registered_model_version)
    registry.update_model_version(
        MODEL_NAME,
        version,
        description=f"IrisMLP lr={config.lr}, hidden={config.hidden}, test_accuracy={accuracy:.4f}",
    )
    return version, accuracy


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lr", type=float)
    parser.add_argument("--hidden", type=int)
    args = parser.parse_args(argv)

    config = TrainConfig(**load_params("train"))
    overrides = {k: v for k, v in vars(args).items() if v is not None}
    config = dataclasses.replace(config, **overrides)

    version, accuracy = register(config)
    print(f"lr={config.lr}, hidden={config.hidden}: accuracy={accuracy:.4f}")
    print(f"registered {MODEL_NAME} version {version}")


if __name__ == "__main__":
    main()
