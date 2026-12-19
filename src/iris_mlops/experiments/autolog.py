"""Автологирование: Lightning сам гоняет эпохи, mlflow.pytorch.autolog сам пишет в MLflow.

Lightning стоит в отдельной группе зависимостей, запуск:
    uv run --group lightning python -m iris_mlops.experiments.autolog
"""

import lightning as L
import mlflow
import mlflow.pytorch
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from iris_mlops.experiments.runs import TEST, TRACKING_URI, TRAIN
from iris_mlops.model import IrisMLP
from iris_mlops.training import load_tensors


class IrisModule(L.LightningModule):
    def __init__(self, mean: torch.Tensor, std: torch.Tensor, hidden: int, lr: float) -> None:
        super().__init__()
        self.lr = lr
        self.model = IrisMLP(mean, std, hidden)
        self.loss_fn = nn.CrossEntropyLoss()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.model(x)

    def training_step(self, batch, batch_idx):
        x, y = batch
        loss = self.loss_fn(self(x), y)
        self.log("train_loss", loss, on_step=False, on_epoch=True)
        return loss

    def validation_step(self, batch, batch_idx):
        x, y = batch
        logits = self(x)
        self.log("val_loss", self.loss_fn(logits, y))
        self.log("val_accuracy", (logits.argmax(1) == y).float().mean())

    def configure_optimizers(self):
        return torch.optim.Adam(self.parameters(), lr=self.lr)


def train(lr: float, epochs: int, hidden: int) -> None:
    L.seed_everything(42)
    x_train, y_train = load_tensors(TRAIN)
    x_val, y_val = load_tensors(TEST)
    train_loader = DataLoader(TensorDataset(x_train, y_train), batch_size=16, shuffle=True)
    val_loader = DataLoader(TensorDataset(x_val, y_val), batch_size=64)
    module = IrisModule(x_train.mean(0), x_train.std(0), hidden=hidden, lr=lr)
    trainer = L.Trainer(
        max_epochs=epochs,
        accelerator="cpu",
        devices=1,
        enable_progress_bar=False,
        logger=False,
        enable_checkpointing=False,
    )
    with mlflow.start_run(run_name=f"lr={lr}, hidden={hidden}"):
        trainer.fit(module, train_loader, val_loader)


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment("iris-autolog")
    mlflow.pytorch.autolog()
    train(lr=0.01, epochs=30, hidden=16)
    train(lr=0.1, epochs=30, hidden=32)
    train(lr=0.001, epochs=60, hidden=16)


if __name__ == "__main__":
    main()
