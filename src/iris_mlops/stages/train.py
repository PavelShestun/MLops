"""Стадия train: базовая модель «ближайший центроид».

Для каждого класса считаем средний вектор признаков. Это заглушка, чтобы
пайплайн был полным; в ДЗ 5 заменим её нейросетью на PyTorch.
"""

import json
from pathlib import Path

from iris_mlops.dataset import TARGET, features_of, read_rows

TRAIN = Path("data/split/train.csv")
MODEL = Path("models/centroids.json")


def main() -> None:
    sums: dict[str, list[float]] = {}
    counts: dict[str, int] = {}
    for row in read_rows(TRAIN):
        label = row[TARGET]
        vector = features_of(row)
        acc = sums.setdefault(label, [0.0] * len(vector))
        sums[label] = [a + v for a, v in zip(acc, vector, strict=True)]
        counts[label] = counts.get(label, 0) + 1

    centroids = {label: [s / counts[label] for s in sums[label]] for label in sorted(sums)}
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    MODEL.write_text(json.dumps(centroids, indent=2) + "\n")
    print(f"train: центроиды для классов {list(centroids)}")


if __name__ == "__main__":
    main()
