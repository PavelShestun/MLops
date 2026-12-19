"""Тесты нейросети: форма выхода, сохранение/загрузка, обучение уменьшает loss."""

import json
from pathlib import Path

import pytest
import torch

from iris_mlops.model import IrisMLP, load_model, save_model
from iris_mlops.stages import evaluate, prepare, split, train
from iris_mlops.training import TrainConfig, evaluate_accuracy, fit, predict

FAST = TrainConfig(lr=0.05, epochs=30, hidden=8, batch_size=4, seed=0)


@pytest.fixture
def toy_data():
    """Два хорошо разделимых облака точек вместо настоящих ирисов."""
    generator = torch.Generator().manual_seed(0)
    x0 = torch.randn(20, 4, generator=generator)
    x2 = torch.randn(20, 4, generator=generator) + 5
    x = torch.cat([x0, x2])
    y = torch.tensor([0] * 20 + [2] * 20)
    return x, y


def test_output_shape():
    model = IrisMLP(torch.zeros(4), torch.ones(4), hidden=8)
    assert model(torch.zeros(5, 4)).shape == (5, 3)


def test_standardization_is_inside_model():
    mean, std = torch.tensor([1.0, 2.0, 3.0, 4.0]), torch.tensor([2.0, 2.0, 2.0, 2.0])
    model = IrisMLP(mean, std, hidden=8)
    # Вход, равный среднему, после нормализации — нулевой вектор
    expected = model.net(torch.zeros(1, 4))
    assert torch.allclose(model(mean.unsqueeze(0)), expected)


def test_fit_reduces_loss_and_learns(toy_data):
    x, y = toy_data
    model, losses = fit(x, y, FAST)
    assert len(losses) == FAST.epochs
    assert losses[-1] < losses[0] / 5
    assert evaluate_accuracy(model, x, y) == 1.0


def test_fit_is_reproducible(toy_data):
    x, y = toy_data
    _, first = fit(x, y, FAST)
    _, second = fit(x, y, FAST)
    assert first == second


def test_on_epoch_callback(toy_data):
    x, y = toy_data
    seen = []
    fit(x, y, FAST, on_epoch=lambda epoch, loss: seen.append(epoch))
    assert seen == list(range(FAST.epochs))


def test_save_and_load_roundtrip(toy_data, tmp_path):
    x, y = toy_data
    model, _ = fit(x, y, FAST)
    path = tmp_path / "model.pt"
    save_model(model, path)

    loaded = load_model(path)
    assert loaded.hidden == FAST.hidden
    assert torch.equal(predict(loaded, x), predict(model, x))


def test_full_pipeline_writes_metrics(project_dir):
    Path("params.yaml").write_text(
        Path("params.yaml").read_text()
        + "train:\n  lr: 0.05\n  epochs: 20\n  hidden: 8\n  batch_size: 4\n  seed: 0\n"
    )
    for stage in (prepare, split, train, evaluate):
        stage.main()

    assert Path("models/model.pt").exists()
    metrics = json.loads(Path("metrics.json").read_text())
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert metrics["n_test"] == len(Path("data/split/test.csv").read_text().splitlines()) - 1
