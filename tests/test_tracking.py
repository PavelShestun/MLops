"""Стадия train + MLflow: трекинг включается только переменной MLFLOW_TRACKING_URI."""

import mlflow
import pytest

from iris_mlops import tracking
from iris_mlops.stages import prepare, split, train

TRAIN_PARAMS = """
train:
  lr: 0.01
  epochs: 3
  hidden: 4
  batch_size: 4
  seed: 0
"""


@pytest.fixture
def split_data(project_dir):
    with (project_dir / "params.yaml").open("a") as f:
        f.write(TRAIN_PARAMS)
    prepare.main()
    split.main()
    return project_dir


def test_train_without_uri_does_not_touch_mlflow(split_data, capsys):
    train.main()
    assert "MLflow" not in capsys.readouterr().out
    assert not (split_data / "mlruns").exists()


def test_train_logs_run_with_provenance_tags(split_data, monkeypatch, capsys):
    uri = f"sqlite:///{split_data / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.setenv("DVC_EXP_NAME", "test-exp")

    train.main()

    assert "MLflow run" in capsys.readouterr().out
    run = mlflow.search_runs(experiment_names=[tracking.EXPERIMENT]).iloc[0]
    assert run["params.hidden"] == "4"
    assert run["tags.dvc_exp"] == "test-exp"
    assert run["tags.git_commit"] == "unknown"  # tmp_path — не git-репозиторий
    assert run["tags.train_data_md5"] == tracking.md5(split_data / "data/split/train.csv")
    artifacts = mlflow.MlflowClient().list_artifacts(run["run_id"])
    assert [a.path for a in artifacts] == ["model.pt"]
