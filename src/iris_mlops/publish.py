"""Выпуск версии модели: models/model.onnx → $MODEL_DIR/$MODEL_VERSION/ + metadata.json.

Последний шаг в образе обучения, после стадий train → evaluate → export:
    MODEL_DIR=artifacts MODEL_VERSION=v2 python -m iris_mlops.publish

Без MODEL_VERSION шаг ничего не делает. Версия неизменяема: если её каталог уже есть,
выпуск отказывает. Новая модель — новое имя версии, а сервис выбирает версию
переменной MODEL_PATH.
"""

import hashlib
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from iris_mlops.dataset import env_overrides, load_params
from iris_mlops.tracking import git_commit

ONNX = Path("models/model.onnx")
METRICS = Path("metrics.json")


def build_metadata(version: str) -> dict[str, Any]:
    """Паспорт версии: качество, параметры обучения и происхождение файла."""
    metrics = json.loads(METRICS.read_text())
    return {
        "version": version,
        "accuracy": metrics["accuracy"],
        "n_test": metrics["n_test"],
        "params": env_overrides(load_params("train"), "TRAIN_"),
        "onnx_md5": hashlib.md5(ONNX.read_bytes()).hexdigest(),
        "git_commit": git_commit(),
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def publish(model_dir: Path, version: str) -> Path:
    out = model_dir / version
    if out.exists():
        raise SystemExit(
            f"publish: версия {version} уже есть в {model_dir} — нужна новая MODEL_VERSION"
        )
    metadata = build_metadata(version)
    out.mkdir(parents=True)
    shutil.copy2(ONNX, out / "model.onnx")
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n")
    print(f"publish: {out}, accuracy {metadata['accuracy']}, params {metadata['params']}")
    return out


def main() -> None:
    version = os.getenv("MODEL_VERSION")
    if not version:  # выпуск — явное решение: без версии образ только обучает модель
        print("publish: MODEL_VERSION не задана — версия не выпускается")
        return
    publish(Path(os.getenv("MODEL_DIR", "artifacts")), version)


if __name__ == "__main__":
    main()
