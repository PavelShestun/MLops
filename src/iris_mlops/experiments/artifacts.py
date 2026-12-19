"""Те же три run, но с артефактами: график loss, матрица ошибок и сама модель."""

from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")  # рисуем в файл, без окна — в WSL и CI дисплея нет

import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import mlflow.pytorch  # noqa: E402
import torch  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from iris_mlops.experiments.runs import run_experiment  # noqa: E402
from iris_mlops.labels import CLASS_NAMES  # noqa: E402
from iris_mlops.model import IrisMLP  # noqa: E402
from iris_mlops.training import predict  # noqa: E402


def plot_loss(losses: list[float]) -> Figure:
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(losses)
    ax.set_xlabel("epoch")
    ax.set_ylabel("train loss")
    ax.set_title("Обучение IrisMLP")
    return fig


def plot_confusion(model: IrisMLP, x: torch.Tensor, y: torch.Tensor) -> Figure:
    """Матрица ошибок: строка — истинный класс, столбец — предсказанный."""
    n = len(CLASS_NAMES)
    matrix = torch.zeros(n, n, dtype=torch.long)
    for true, pred in zip(y.tolist(), predict(model, x).tolist(), strict=True):
        matrix[true, pred] += 1

    fig, ax = plt.subplots(figsize=(5, 4))
    ax.imshow(matrix.numpy(), cmap="Blues")
    ax.set_xticks(range(n), CLASS_NAMES)
    ax.set_yticks(range(n), CLASS_NAMES)
    ax.set_xlabel("предсказано")
    ax.set_ylabel("на самом деле")
    for i in range(n):
        for j in range(n):
            ax.text(j, i, str(matrix[i, j].item()), ha="center", va="center")
    fig.tight_layout()
    return fig


def log_outputs(model: IrisMLP, losses: list[float], x_test: torch.Tensor, y_test: torch.Tensor):
    # 1) Готовый файл → log_artifact
    fig = plot_loss(losses)
    with TemporaryDirectory() as directory:
        loss_path = Path(directory) / "loss.png"
        fig.savefig(loss_path)
        mlflow.log_artifact(str(loss_path))
    plt.close(fig)

    # 2) Фигура matplotlib напрямую → log_figure
    fig = plot_confusion(model, x_test, y_test)
    mlflow.log_figure(fig, "confusion_matrix.png")
    plt.close(fig)

    # 3) Модель целиком: веса, окружение, пример входа
    mlflow.pytorch.log_model(
        model,
        name="model",
        input_example=x_test[:5].numpy(),
        serialization_format="pickle",
    )


if __name__ == "__main__":
    run_experiment(log_outputs=log_outputs)
