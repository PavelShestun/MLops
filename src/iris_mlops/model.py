"""Нейросеть для Iris: 4 признака → скрытый слой → 3 класса."""

from pathlib import Path

import torch
from torch import nn

N_FEATURES = 4
N_CLASSES = 3


class IrisMLP(nn.Module):
    """Двухслойный перцептрон со встроенной стандартизацией входа.

    Среднее и отклонение признаков хранятся внутри модели как буферы
    (сохраняются вместе с весами, но не обучаются). Поэтому модель принимает
    сырые сантиметры, и при экспорте в ONNX (ДЗ 7) нормализация уедет вместе с ней.
    """

    mean: torch.Tensor
    std: torch.Tensor

    def __init__(self, mean: torch.Tensor, std: torch.Tensor, hidden: int = 16) -> None:
        super().__init__()
        self.hidden = hidden
        self.register_buffer("mean", mean.clone())
        self.register_buffer("std", std.clone())
        self.net = nn.Sequential(
            nn.Linear(N_FEATURES, hidden),
            nn.ReLU(),
            nn.Linear(hidden, N_CLASSES),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net((x - self.mean) / self.std)


def save_model(model: IrisMLP, path: Path) -> None:
    """Сохранить веса и размер скрытого слоя (state_dict, без pickle всего объекта)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"hidden": model.hidden, "state_dict": model.state_dict()}, path)


def load_model(path: Path) -> IrisMLP:
    checkpoint = torch.load(path, weights_only=True)
    model = IrisMLP(torch.zeros(N_FEATURES), torch.ones(N_FEATURES), checkpoint["hidden"])
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model
