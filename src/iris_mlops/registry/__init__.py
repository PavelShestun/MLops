"""MLflow Model Registry для IrisMLP: версии, стадии, алиасы, загрузка по URI.

Адрес сервера берётся из штатной переменной MLFLOW_TRACKING_URI.
"""

import os

from mlflow import MlflowClient

MODEL_NAME = "iris-mlp"


def client() -> MlflowClient:
    """Клиент MLflow; без MLFLOW_TRACKING_URI — понятная ошибка, а не тихий локальный mlflow.db."""
    uri = os.getenv("MLFLOW_TRACKING_URI")
    if not uri:
        raise SystemExit("Задайте MLFLOW_TRACKING_URI, например http://127.0.0.1:5000")
    return MlflowClient(tracking_uri=uri)
