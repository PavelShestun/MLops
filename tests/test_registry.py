"""Model Registry на SQLite во временной папке: версии, стадии, алиас, загрузка по URI."""

import mlflow
import pytest
from mlflow.exceptions import MlflowException

from iris_mlops.registry import MODEL_NAME, alias, client, load, register, stage
from iris_mlops.stages import prepare, split

TRAIN_PARAMS = """
train:
  lr: 0.01
  epochs: 5
  hidden: 4
  batch_size: 4
  seed: 0
"""


@pytest.fixture
def registry(project_dir, monkeypatch):
    with (project_dir / "params.yaml").open("a") as f:
        f.write(TRAIN_PARAMS)
    prepare.main()
    split.main()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{project_dir / 'mlflow.db'}")
    monkeypatch.setattr(register, "PIP_REQUIREMENTS", ["torch"])
    yield client()
    mlflow.end_run()


def test_client_requires_tracking_uri(project_dir):
    with pytest.raises(SystemExit, match="MLFLOW_TRACKING_URI"):
        client()


@pytest.mark.filterwarnings("ignore:.*transition_model_version_stage.*:FutureWarning")
def test_register_versions_stage_and_alias(registry, capsys):
    register.main(["--lr", "0.001"])
    register.main([])
    assert "registered iris-mlp version 2" in capsys.readouterr().out

    v1 = registry.get_model_version(MODEL_NAME, "1")
    assert "lr=0.001" in v1.description

    stage.main(["1", "Staging"])
    assert registry.get_model_version(MODEL_NAME, "1").current_stage == "Staging"

    alias.main(["champion", "1"])
    assert load.main([f"models:/{MODEL_NAME}@champion"]) in {"setosa", "versicolor", "virginica"}
    first = registry.get_model_version_by_alias(MODEL_NAME, "champion")

    alias.main(["champion", "2"])
    second = registry.get_model_version_by_alias(MODEL_NAME, "champion")
    assert (str(first.version), str(second.version)) == ("1", "2")
    assert first.run_id != second.run_id


def test_at_sign_means_alias_not_version(registry):
    register.main([])
    with pytest.raises(MlflowException, match="alias 1 not found"):
        load.main([f"models:/{MODEL_NAME}@1"])
