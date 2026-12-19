"""Найти лучший run через Python API: search_runs возвращает таблицу pandas."""

import mlflow

from iris_mlops.experiments.runs import EXPERIMENT, TRACKING_URI

FINISHED = "attributes.status = 'FINISHED'"


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)

    runs = mlflow.search_runs(
        experiment_names=[EXPERIMENT],
        filter_string=f"{FINISHED} AND metrics.test_accuracy >= 0",
        order_by=["metrics.test_accuracy DESC", "attributes.start_time DESC"],
    )
    if runs.empty:
        raise SystemExit("Нет завершённых run: сначала запустите iris_mlops.experiments.runs")

    columns = ["tags.mlflow.runName", "params.lr", "params.hidden", "metrics.test_accuracy"]
    print(runs[columns].to_string(index=False))

    # Параметры MLflow хранит строками, поэтому '16' в кавычках
    good = mlflow.search_runs(
        experiment_names=[EXPERIMENT],
        filter_string=f"{FINISHED} AND params.hidden = '16' AND metrics.test_accuracy > 0.9",
    )
    print(f"\nRun с hidden=16 и accuracy > 0.9: {len(good)}")

    best = runs.iloc[0]
    print(f"Лучший run: {best['tags.mlflow.runName']} ({best['run_id']})")


if __name__ == "__main__":
    main()
