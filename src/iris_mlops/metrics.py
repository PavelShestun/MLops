"""Метрики качества модели."""


def accuracy(correct: int, total: int) -> float:
    """Доля правильных ответов; при total == 0 возвращает 0.0, а не падает."""
    if total == 0:
        return 0.0
    return correct / total
