"""Выпуск версии модели: каталог $MODEL_DIR/$MODEL_VERSION с model.onnx и metadata.json."""

import hashlib
import json

import pytest

from iris_mlops import publish
from iris_mlops.dataset import env_overrides

TRAIN_PARAMS = """
train:
  lr: 0.1
  epochs: 100
  hidden: 4
  batch_size: 16
  seed: 42
"""


@pytest.fixture
def trained(project_dir):
    """Результат стадий evaluate и export без настоящего обучения."""
    with (project_dir / "params.yaml").open("a") as f:
        f.write(TRAIN_PARAMS)
    (project_dir / "models").mkdir()
    (project_dir / "models" / "model.onnx").write_bytes(b"onnx-bytes")
    (project_dir / "metrics.json").write_text('{"accuracy": 0.9778, "n_test": 45}')
    return project_dir


def test_env_overrides_keep_types(monkeypatch):
    monkeypatch.setenv("TRAIN_HIDDEN", "16")
    monkeypatch.setenv("TRAIN_LR", "0.05")
    params = env_overrides({"hidden": 4, "lr": 0.1, "seed": 42}, "TRAIN_")
    assert params == {"hidden": 16, "lr": 0.05, "seed": 42}


def test_publish_writes_model_and_metadata(trained, monkeypatch):
    monkeypatch.setenv("GIT_COMMIT", "abc1234")
    out = publish.publish(trained / "artifacts", "v1")

    assert out == trained / "artifacts" / "v1"
    assert (out / "model.onnx").read_bytes() == b"onnx-bytes"
    meta = json.loads((out / "metadata.json").read_text())
    assert meta["version"] == "v1"
    assert meta["accuracy"] == 0.9778
    assert meta["params"]["hidden"] == 4
    assert meta["onnx_md5"] == hashlib.md5(b"onnx-bytes").hexdigest()
    assert meta["git_commit"] == "abc1234"


def test_publish_records_env_overrides(trained, monkeypatch):
    monkeypatch.setenv("TRAIN_HIDDEN", "16")
    out = publish.publish(trained / "artifacts", "v2")
    assert json.loads((out / "metadata.json").read_text())["params"]["hidden"] == 16


def test_published_version_is_immutable(trained):
    publish.publish(trained / "artifacts", "v1")
    with pytest.raises(SystemExit, match="уже есть"):
        publish.publish(trained / "artifacts", "v1")


def test_main_reads_dir_and_version_from_env(trained, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(trained / "registry"))
    monkeypatch.setenv("MODEL_VERSION", "v7")
    publish.main()
    assert (trained / "registry" / "v7" / "metadata.json").exists()


def test_main_without_version_skips(trained, monkeypatch, capsys):
    monkeypatch.delenv("MODEL_VERSION", raising=False)
    monkeypatch.setenv("MODEL_DIR", str(trained / "registry"))
    publish.main()
    assert "не выпускается" in capsys.readouterr().out
    assert not (trained / "registry").exists()
