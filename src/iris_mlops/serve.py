"""HTTP-сервис: классификация ириса моделью ONNX через ONNX Runtime — без PyTorch.

uv run uvicorn iris_mlops.serve:app --port 8000
MODEL_PATH=/models/model.onnx uvicorn iris_mlops.serve:app --host 0.0.0.0 --port 8000
MODEL_PATH=/models/v2 ...   — каталог версии: model.onnx и metadata.json (iris_mlops.publish)
API_KEY_FILE=/etc/iris-secret/.api-key — /predict требует заголовок X-API-Key с этим ключом

Модуль импортирует только onnxruntime, numpy, fastapi и iris_mlops.labels,
поэтому работает в образе с группой зависимостей serve.
"""

import hashlib
import hmac
import json
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from iris_mlops.labels import CLASS_NAMES


class Model:
    """ONNX-сессия и сведения о файле модели (md5 совпадает с хэшем в dvc.lock).

    path — файл .onnx или каталог версии; metadata.json рядом с моделью необязателен.
    """

    def __init__(self, path: Path) -> None:
        if path.is_dir():
            path = path / "model.onnx"
        self.path = path
        meta = path.parent / "metadata.json"
        self.metadata: dict | None = json.loads(meta.read_text()) if meta.exists() else None
        self.version: str | None = self.metadata["version"] if self.metadata else None
        self.md5 = hashlib.md5(path.read_bytes()).hexdigest()
        self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def probabilities(self, features: list[list[float]]) -> np.ndarray:
        x = np.asarray(features, dtype=np.float32)
        (logits,) = self.session.run(None, {self.input_name: x})
        logits = np.asarray(logits)
        exp = np.exp(logits - logits.max(axis=1, keepdims=True))
        return exp / exp.sum(axis=1, keepdims=True)


model: Model | None = None


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    """Загрузить модель один раз при старте сервиса; без файла сервис не стартует."""
    global model
    model = Model(Path(os.getenv("MODEL_PATH", "models/model.onnx")))
    yield
    model = None


app = FastAPI(title="iris-mlops", lifespan=lifespan)


class Flower(BaseModel):
    # длина и ширина чашелистика, длина и ширина лепестка, см — ровно 4 числа
    features: list[float] = Field(min_length=4, max_length=4)


def _model() -> Model:
    if model is None:  # сюда не попасть, пока lifespan не загрузил модель
        raise RuntimeError("модель не загружена")
    return model


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Проверка ключа для /predict. Ключ лежит в файле (в Kubernetes — том из Secret).

    Файл читается на каждый запрос: когда Secret меняют, kubelet обновляет файл,
    и новый ключ начинает действовать без перезапуска. Без API_KEY_FILE проверки нет.
    """
    key_file = os.getenv("API_KEY_FILE")
    if not key_file:
        return
    try:
        expected = Path(key_file).read_text().strip()
    except FileNotFoundError:  # ключ настроен, но не подключён — никого не пускаем
        raise HTTPException(503, "файл с ключом API не найден") from None
    if x_api_key is None or not hmac.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "нужен заголовок X-API-Key с верным ключом")


@app.get("/health")
def health() -> dict:
    m = _model()
    return {
        "status": "ok",
        "model": {"path": str(m.path), "md5": m.md5, "metadata": m.metadata},
        "auth": "api-key" if os.getenv("API_KEY_FILE") else "off",
    }


@app.post("/predict", dependencies=[Depends(require_api_key)])
def predict(flower: Flower) -> dict:
    m = _model()
    probs = m.probabilities([flower.features])[0]
    best = int(probs.argmax())
    return {
        "class": CLASS_NAMES[best],
        "probabilities": {
            name: round(float(p), 4) for name, p in zip(CLASS_NAMES, probs, strict=True)
        },
        "model_version": m.version,
        "model_md5": m.md5,
    }
