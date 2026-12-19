"""Загрузить модель по URI реестра и классифицировать один цветок.

uv run python -m iris_mlops.registry.load 'models:/iris-mlp/1'          # номер версии
uv run python -m iris_mlops.registry.load 'models:/iris-mlp/Staging'    # стадия
uv run python -m iris_mlops.registry.load 'models:/iris-mlp@champion'   # алиас
"""

import os
import sys

import mlflow.pyfunc
import numpy as np

from iris_mlops.labels import class_name
from iris_mlops.registry import client

# длина и ширина чашелистика, длина и ширина лепестка, см; батч из одной строки.
# Это versicolor из тестовой выборки, на котором слабая версия модели ошибается.
FLOWER = np.array([[7.0, 3.2, 4.7, 1.4]], dtype=np.float32)


def main(argv: list[str] | None = None) -> str:
    uri = (argv if argv is not None else sys.argv[1:])[0]
    os.environ.setdefault("MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR", "false")
    mlflow.set_tracking_uri(client().tracking_uri)
    model = mlflow.pyfunc.load_model(uri)
    logits = np.asarray(model.predict(FLOWER))[0]
    probabilities = np.exp(logits - logits.max())
    probabilities /= probabilities.sum()
    prediction = class_name(int(probabilities.argmax()))
    print("loaded:", uri)
    print("run id:", model.metadata.run_id)
    print("probabilities:", [round(float(p), 3) for p in probabilities])
    print("prediction:", prediction)
    return prediction


if __name__ == "__main__":
    main()
