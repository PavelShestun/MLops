"""Чтение и запись CSV с ирисами и загрузка параметров пайплайна."""

import csv
import os
from pathlib import Path
from typing import Any

import yaml

FEATURES: tuple[str, ...] = ("sepal_length", "sepal_width", "petal_length", "petal_width")
TARGET = "label"

Row = dict[str, str]


def read_rows(path: Path) -> list[Row]:
    """Прочитать CSV с заголовком в список словарей."""
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path: Path, rows: list[Row], fieldnames: list[str]) -> None:
    """Записать список словарей в CSV, создав каталог при необходимости."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def features_of(row: Row) -> list[float]:
    """Вектор из четырёх признаков строки."""
    return [float(row[name]) for name in FEATURES]


def load_params(section: str, path: Path = Path("params.yaml")) -> dict[str, Any]:
    """Секция params.yaml — тот же файл читает DVC, чтобы отслеживать параметры."""
    return yaml.safe_load(path.read_text())[section]


def env_overrides(params: dict[str, Any], prefix: str) -> dict[str, Any]:
    """Переопределить параметры переменными окружения: TRAIN_HIDDEN=16 → hidden=16.

    Тип значения берётся из params.yaml. Так настраивают запуск готового образа без
    пересборки. DVC такие переопределения не видит — фактические значения
    сохраняются в metadata.json версии и в MLflow.
    """
    result = dict(params)
    for key, value in params.items():
        if (raw := os.getenv(prefix + key.upper())) is not None:
            result[key] = type(value)(raw)
    return result
