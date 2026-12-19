"""Общие фикстуры: conftest.py pytest подхватывает сам, импортировать его не нужно."""

import pytest

RAW_CSV = """sepal_length,sepal_width,petal_length,petal_width,species
5.1,3.5,1.4,0.2,setosa
4.9,3.0,1.4,0.2,setosa
4.7,3.2,1.3,0.2,setosa
5.0,3.6,1.4,0.2,setosa
7.0,3.2,4.7,1.4,versicolor
6.4,3.2,4.5,1.5,versicolor
6.9,3.1,4.9,1.5,versicolor
5.5,2.3,4.0,1.3,versicolor
6.3,3.3,6.0,2.5,virginica
5.8,2.7,5.1,1.9,virginica
7.1,3.0,5.9,2.1,virginica
5.8,2.7,5.1,1.9,virginica
"""

PARAMS_YAML = """prepare:
  drop_duplicates: true
split:
  test_ratio: 0.25
  seed: 42
"""


@pytest.fixture
def project_dir(tmp_path, monkeypatch):
    """Мини-проект во временной папке: 12 строк сырых данных (1 дубликат) и params.yaml.

    monkeypatch.chdir переходит в эту папку на время теста, поэтому стадии
    с относительными путями (data/raw/iris.csv) работают с ней, а не с настоящим проектом.
    """
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "raw" / "iris.csv").write_text(RAW_CSV)
    (tmp_path / "params.yaml").write_text(PARAMS_YAML)
    # тесты не должны писать в настоящий MLflow, даже если переменная задана в терминале
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    monkeypatch.delenv("MODEL_VERSION", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path
