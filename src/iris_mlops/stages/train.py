"""Стадия train: обучить IrisMLP с параметрами из params.yaml → models/model.pt."""

from pathlib import Path

from iris_mlops.dataset import load_params
from iris_mlops.model import save_model
from iris_mlops.training import TrainConfig, fit, load_tensors

TRAIN = Path("data/split/train.csv")
MODEL = Path("models/model.pt")


def main() -> None:
    config = TrainConfig(**load_params("train"))
    x, y = load_tensors(TRAIN)
    model, losses = fit(x, y, config)
    save_model(model, MODEL)
    print(f"train: {config}, loss {losses[0]:.3f} → {losses[-1]:.3f}")


if __name__ == "__main__":
    main()
