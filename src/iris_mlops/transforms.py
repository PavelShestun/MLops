"""Преобразования данных: батчи для обучения и стандартизация признаков."""

import statistics


def make_batches[T](data: list[T], batch_size: int) -> list[list[T]]:
    """Разбить список на батчи по batch_size элементов; последний может быть короче."""
    if batch_size <= 0:
        raise ValueError(f"batch_size должен быть положительным, получено {batch_size}")
    return [data[i : i + batch_size] for i in range(0, len(data), batch_size)]


def standardize(values: list[float]) -> list[float]:
    """Привести значения к среднему 0 и стандартному отклонению 1 (z-score).

    Нейросети учатся заметно лучше, когда признаки одного масштаба.
    Если все значения одинаковые, отклонение 0 — возвращаем нули.
    """
    mean = statistics.fmean(values)
    std = statistics.pstdev(values)
    if std == 0:
        return [0.0 for _ in values]
    return [(v - mean) / std for v in values]
