"""Интеграционные тесты стадий пайплайна на маленьком наборе во временной папке."""

from collections import Counter
from pathlib import Path

from iris_mlops.dataset import FEATURES, TARGET, read_rows
from iris_mlops.stages import prepare, split


def test_prepare_drops_duplicate_and_encodes_labels(project_dir):
    prepare.main()

    rows = read_rows(Path("data/prepared/iris.csv"))
    assert len(rows) == 11  # 12 строк минус 1 дубликат
    assert list(rows[0]) == [*FEATURES, TARGET]
    assert Counter(row[TARGET] for row in rows) == {"0": 4, "1": 4, "2": 3}


def test_prepare_keeps_duplicates_when_disabled(project_dir):
    params = Path("params.yaml")
    params.write_text(params.read_text().replace("drop_duplicates: true", "drop_duplicates: false"))

    prepare.main()

    assert len(read_rows(Path("data/prepared/iris.csv"))) == 12


def test_split_is_stratified_and_complete(project_dir):
    prepare.main()
    split.main()

    train = read_rows(Path("data/split/train.csv"))
    test = read_rows(Path("data/split/test.csv"))
    assert len(train) + len(test) == 11
    # стратификация: в test есть каждый класс
    assert {row[TARGET] for row in test} == {"0", "1", "2"}


def test_split_is_reproducible(project_dir):
    prepare.main()
    split.main()
    first = Path("data/split/test.csv").read_text()
    split.main()
    assert Path("data/split/test.csv").read_text() == first
