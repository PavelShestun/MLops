"""Обучение IrisMLP мини-батчами и оценка точности."""

import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import torch
from torch import nn

from iris_mlops.dataset import TARGET, features_of, read_rows
from iris_mlops.metrics import accuracy
from iris_mlops.model import IrisMLP
from iris_mlops.transforms import make_batches


@dataclass(frozen=True)
class TrainConfig:
    lr: float = 0.01
    epochs: int = 100
    hidden: int = 16
    batch_size: int = 16
    seed: int = 42


def load_tensors(path: Path) -> tuple[torch.Tensor, torch.Tensor]:
    """CSV после стадии split → (X float32 [n, 4], y int64 [n])."""
    rows = read_rows(path)
    x = torch.tensor([features_of(row) for row in rows], dtype=torch.float32)
    y = torch.tensor([int(row[TARGET]) for row in rows], dtype=torch.long)
    return x, y


def fit(
    x: torch.Tensor,
    y: torch.Tensor,
    config: TrainConfig,
    on_epoch: Callable[[int, float], None] | None = None,
) -> tuple[IrisMLP, list[float]]:
    """Обучить модель; on_epoch(epoch, loss) вызывается после каждой эпохи (для MLflow)."""
    torch.manual_seed(config.seed)
    rng = random.Random(config.seed)

    model = IrisMLP(x.mean(dim=0), x.std(dim=0).clamp_min(1e-8), config.hidden)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.lr)
    loss_fn = nn.CrossEntropyLoss()

    indices = list(range(len(x)))
    losses: list[float] = []
    model.train()
    for epoch in range(config.epochs):
        rng.shuffle(indices)
        epoch_loss = 0.0
        for batch in make_batches(indices, config.batch_size):
            optimizer.zero_grad()
            loss = loss_fn(model(x[batch]), y[batch])
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * len(batch)
        losses.append(epoch_loss / len(x))
        if on_epoch is not None:
            on_epoch(epoch, losses[-1])
    model.eval()
    return model, losses


def predict(model: nn.Module, x: torch.Tensor) -> torch.Tensor:
    with torch.no_grad():
        return model(x).argmax(dim=1)


def evaluate_accuracy(model: nn.Module, x: torch.Tensor, y: torch.Tensor) -> float:
    correct = int((predict(model, x) == y).sum().item())
    return accuracy(correct, len(y))
