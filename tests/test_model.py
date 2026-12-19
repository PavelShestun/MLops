"""Тесты модели «ближайший центроид»: train и evaluate на мини-проекте из conftest."""

import json
from pathlib import Path

import pytest

from iris_mlops.dataset import FEATURES, TARGET, read_rows
from iris_mlops.stages import evaluate, prepare, split, train


def test_predict_picks_nearest_centroid():
    centroids = {"0": [0.0, 0.0], "1": [10.0, 10.0]}
    assert evaluate.predict(centroids, [1.0, 2.0]) == "0"
    assert evaluate.predict(centroids, [9.0, 8.0]) == "1"


def test_full_pipeline_writes_metrics(project_dir):
    for stage in (prepare, split, train, evaluate):
        stage.main()

    model = json.loads(Path("models/centroids.json").read_text())
    assert set(model) == {"0", "1", "2"}
    assert all(len(vector) == 4 for vector in model.values())

    metrics = json.loads(Path("metrics.json").read_text())
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert metrics["n_test"] == len(Path("data/split/test.csv").read_text().splitlines()) - 1


@pytest.mark.parametrize("label", ["0", "1", "2"])
def test_centroid_is_mean_of_class(project_dir, label):
    prepare.main()
    split.main()
    train.main()

    rows = [r for r in read_rows(Path("data/split/train.csv")) if r[TARGET] == label]
    model = json.loads(Path("models/centroids.json").read_text())
    expected = [sum(float(r[f]) for r in rows) / len(rows) for f in FEATURES]
    assert model[label] == pytest.approx(expected)
