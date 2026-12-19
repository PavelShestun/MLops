"""HTTP-сервис на ONNX: /health, /predict и проверка входа."""

import hashlib

import pytest
import torch
from fastapi.testclient import TestClient

from iris_mlops.model import IrisMLP
from iris_mlops.onnx_export import export_onnx
from iris_mlops.serve import app


@pytest.fixture(scope="module")
def onnx_path(tmp_path_factory):
    """Модель, которая всегда отвечает «setosa»: смещение выхода у класса 0 огромное."""
    model = IrisMLP(torch.zeros(4), torch.ones(4), hidden=4).eval()
    with torch.no_grad():
        for p in model.parameters():
            p.zero_()
        *_, last_bias = model.parameters()  # смещение выходного слоя
        last_bias[0] = 10.0
    path = tmp_path_factory.mktemp("serve") / "model.onnx"
    export_onnx(model, path)
    return path


@pytest.fixture
def client(onnx_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(onnx_path))
    monkeypatch.delenv("API_KEY_FILE", raising=False)  # без ключа, даже если задан в терминале
    with TestClient(app) as c:  # with — запускает lifespan, то есть загрузку модели
        yield c


def test_health_reports_model_md5(client, onnx_path):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["model"]["md5"] == hashlib.md5(onnx_path.read_bytes()).hexdigest()


def test_predict_returns_class_and_probabilities(client):
    body = client.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]}).json()
    assert body["class"] == "setosa"
    assert sum(body["probabilities"].values()) == pytest.approx(1.0, abs=1e-3)


@pytest.mark.parametrize("features", [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0, 5.0], ["a", 1, 2, 3]])
def test_predict_rejects_bad_input(client, features):
    assert client.post("/predict", json={"features": features}).status_code == 422


def test_missing_model_fails_at_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "nope.onnx"))
    with pytest.raises(FileNotFoundError), TestClient(app):
        pass


def test_version_dir_with_metadata(onnx_path, tmp_path, monkeypatch):
    """MODEL_PATH — каталог версии, как его создаёт iris_mlops.publish."""
    version_dir = tmp_path / "v2"
    version_dir.mkdir()
    (version_dir / "model.onnx").write_bytes(onnx_path.read_bytes())
    (version_dir / "metadata.json").write_text('{"version": "v2", "accuracy": 0.97}')
    monkeypatch.setenv("MODEL_PATH", str(version_dir))

    with TestClient(app) as c:
        health = c.get("/health").json()
        answer = c.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]}).json()

    assert health["model"]["path"] == str(version_dir / "model.onnx")
    assert health["model"]["metadata"]["accuracy"] == 0.97
    assert answer["model_version"] == "v2"


def test_model_file_without_metadata_has_no_version(client):
    assert client.get("/health").json()["model"]["metadata"] is None
    answer = client.post("/predict", json={"features": [5.1, 3.5, 1.4, 0.2]}).json()
    assert answer["model_version"] is None


FLOWER = {"features": [5.1, 3.5, 1.4, 0.2]}


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    path = tmp_path / ".api-key"
    path.write_text("s3cret\n")  # перевод строки в конце — как часто бывает в файлах
    monkeypatch.setenv("API_KEY_FILE", str(path))
    return path


def test_predict_requires_api_key(client, key_file):
    assert client.get("/health").json()["auth"] == "api-key"  # /health открыт для проб
    assert client.post("/predict", json=FLOWER).status_code == 401
    wrong = client.post("/predict", json=FLOWER, headers={"X-API-Key": "nope"})
    assert wrong.status_code == 401
    ok = client.post("/predict", json=FLOWER, headers={"X-API-Key": "s3cret"})
    assert ok.status_code == 200


def test_rotated_key_works_without_restart(client, key_file):
    key_file.write_text("new-key")  # так kubelet обновляет файл из Secret
    assert client.post("/predict", json=FLOWER, headers={"X-API-Key": "s3cret"}).status_code == 401
    assert client.post("/predict", json=FLOWER, headers={"X-API-Key": "new-key"}).status_code == 200


def test_missing_key_file_closes_predict(client, tmp_path, monkeypatch):
    monkeypatch.setenv("API_KEY_FILE", str(tmp_path / "absent"))
    assert client.post("/predict", json=FLOWER).status_code == 503


def test_auth_off_without_key_file(client):
    assert client.get("/health").json()["auth"] == "off"
