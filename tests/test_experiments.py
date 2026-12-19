"""Тесты MLflow-экспериментов без сервера: трекинг в SQLite во временной папке."""

import mlflow
import pytest

from iris_mlops.experiments import artifacts, runs, search
from iris_mlops.stages import prepare, split
from iris_mlops.training import TrainConfig, fit, load_tensors


@pytest.fixture
def tracking(project_dir, monkeypatch):
    """Мини-проект из conftest + локальный tracking URI вместо http-сервера."""
    prepare.main()
    split.main()
    uri = f"sqlite:///{project_dir / 'mlflow.db'}"
    monkeypatch.setattr(runs, "TRACKING_URI", uri)
    monkeypatch.setattr(search, "TRACKING_URI", uri)
    monkeypatch.setattr(runs, "RUNS", [TrainConfig(epochs=5, hidden=4), TrainConfig(epochs=5)])
    yield uri
    mlflow.end_run()  # на случай, если тест упал внутри run


def test_run_experiment_logs_params_and_metrics(tracking):
    runs.run_experiment()

    logged = mlflow.search_runs(experiment_names=[runs.EXPERIMENT])
    assert len(logged) == 2
    assert set(logged["params.hidden"]) == {"4", "16"}
    assert logged["metrics.test_accuracy"].between(0, 1).all()

    history = mlflow.MlflowClient().get_metric_history(logged.iloc[0].run_id, "train_loss")
    assert [m.step for m in history] == list(range(5))


def test_search_prints_best_run(tracking, capsys):
    runs.run_experiment()
    search.main()
    assert "Лучший run:" in capsys.readouterr().out


def test_search_without_runs_exits(tracking):
    mlflow.set_tracking_uri(tracking)
    with pytest.raises(SystemExit):
        search.main()


def test_plots_are_figures(tracking):
    x, y = load_tensors(runs.TRAIN)
    model, losses = fit(x, y, TrainConfig(epochs=3))
    assert artifacts.plot_loss(losses).axes[0].get_xlabel() == "epoch"
    confusion = artifacts.plot_confusion(model, x, y)
    # в каждой из 9 клеток матрицы подписано число
    assert len(confusion.axes[0].texts) == 9
