"""Стадия split: стратифицированно разбить данные на train и test."""

import random
from collections import defaultdict
from pathlib import Path

from iris_mlops.dataset import FEATURES, TARGET, Row, load_params, read_rows, write_rows

PREPARED = Path("data/prepared/iris.csv")
TRAIN = Path("data/split/train.csv")
TEST = Path("data/split/test.csv")


def main() -> None:
    params = load_params("split")
    rng = random.Random(params["seed"])

    by_class: dict[str, list[Row]] = defaultdict(list)
    for row in read_rows(PREPARED):
        by_class[row[TARGET]].append(row)

    train: list[Row] = []
    test: list[Row] = []
    # Стратификация: в test попадает одна и та же доля каждого класса
    for label in sorted(by_class):
        rows = by_class[label]
        rng.shuffle(rows)
        n_test = round(len(rows) * params["test_ratio"])
        test.extend(rows[:n_test])
        train.extend(rows[n_test:])

    columns = [*FEATURES, TARGET]
    write_rows(TRAIN, train, columns)
    write_rows(TEST, test, columns)
    print(f"split: train={len(train)}, test={len(test)} (test_ratio={params['test_ratio']})")


if __name__ == "__main__":
    main()
