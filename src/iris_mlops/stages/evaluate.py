"""Стадия evaluate: accuracy модели на тестовой выборке → metrics.json."""

import json
import math
from pathlib import Path

from iris_mlops.dataset import TARGET, features_of, read_rows
from iris_mlops.metrics import accuracy

MODEL = Path("models/centroids.json")
TEST = Path("data/split/test.csv")
METRICS = Path("metrics.json")


def predict(centroids: dict[str, list[float]], vector: list[float]) -> str:
    """Класс, чей центроид ближе всего к вектору (евклидово расстояние)."""
    return min(centroids, key=lambda label: math.dist(centroids[label], vector))


def main() -> None:
    centroids = json.loads(MODEL.read_text())
    rows = read_rows(TEST)
    correct = sum(predict(centroids, features_of(row)) == row[TARGET] for row in rows)
    metrics = {"accuracy": round(accuracy(correct, len(rows)), 4), "n_test": len(rows)}
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"evaluate: {metrics}")


if __name__ == "__main__":
    main()
