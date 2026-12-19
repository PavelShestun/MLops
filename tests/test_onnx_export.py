"""Экспорт IrisMLP в ONNX: тот же ответ, что у PyTorch, при любом размере батча."""

import json

import numpy as np
import pytest
import torch

from iris_mlops.model import IrisMLP
from iris_mlops.onnx_export import ParityReport, check_parity, export_onnx, onnx_logits
from iris_mlops.stages import export, prepare, split, train

TRAIN_PARAMS = """
train:
  lr: 0.01
  epochs: 3
  hidden: 4
  batch_size: 4
  seed: 0
"""


def make_model() -> IrisMLP:
    torch.manual_seed(0)
    mean = torch.tensor([5.8, 3.0, 3.8, 1.2])
    std = torch.tensor([0.8, 0.4, 1.8, 0.8])
    return IrisMLP(mean, std, hidden=8).eval()


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    """Экспорт занимает пару секунд — делаем один раз на модуль."""
    model = make_model()
    path = tmp_path_factory.mktemp("onnx") / "model.onnx"
    export_onnx(model, path)
    return model, path


def test_onnx_matches_pytorch(exported):
    model, path = exported
    x = torch.rand(50, 4) * 8  # сантиметры от 0 до 8
    report = check_parity(model, path, x)
    assert report.passed
    assert report.max_abs_diff < 1e-4


@pytest.mark.parametrize("batch", [1, 7, 100])
def test_dynamic_batch(exported, batch):
    _, path = exported
    assert onnx_logits(path, np.zeros((batch, 4), dtype=np.float32)).shape == (batch, 3)


def test_parity_catches_changed_weights(exported):
    _, path = exported
    changed = make_model()
    with torch.no_grad():
        next(changed.parameters()).add_(1.0)  # веса «уехали» после экспорта
    assert not check_parity(changed, path, torch.rand(50, 4) * 8).passed


def test_report_fails_on_large_diff():
    report = ParityReport(n=3, max_abs_diff=0.5, same_predictions=True)
    assert report.to_dict()["passed"] is False


def test_export_stage_writes_onnx_and_report(project_dir):
    with (project_dir / "params.yaml").open("a") as f:
        f.write(TRAIN_PARAMS)
    prepare.main()
    split.main()
    train.main()
    export.main()

    assert (project_dir / "models/model.onnx").stat().st_size > 0
    report = json.loads((project_dir / "parity.json").read_text())
    assert report["passed"] is True
