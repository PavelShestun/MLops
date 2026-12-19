"""Стадия evaluate: accuracy модели на тестовой выборке → metrics.json."""

import json
from pathlib import Path

from iris_mlops.model import load_model
from iris_mlops.training import evaluate_accuracy, load_tensors

MODEL = Path("models/model.pt")
TEST = Path("data/split/test.csv")
METRICS = Path("metrics.json")


def main() -> None:
    model = load_model(MODEL)
    x, y = load_tensors(TEST)
    metrics = {"accuracy": round(evaluate_accuracy(model, x, y), 4), "n_test": len(y)}
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"evaluate: {metrics}")


if __name__ == "__main__":
    main()
