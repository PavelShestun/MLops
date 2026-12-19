"""Метки классов датасета Iris."""

CLASS_NAMES: tuple[str, ...] = ("setosa", "versicolor", "virginica")


def class_name(index: int) -> str:
    """Вернуть название сорта ириса по номеру класса 0..2."""
    if not 0 <= index < len(CLASS_NAMES):
        max_index = len(CLASS_NAMES) - 1
        raise ValueError(f"Номер класса должен быть от 0 до {max_index}, получено {index}")
    return CLASS_NAMES[index]


def class_index(name: str) -> int:
    """Вернуть номер класса по названию сорта (без учёта регистра)."""
    try:
        return CLASS_NAMES.index(name.strip().lower())
    except ValueError:
        raise ValueError(f"Неизвестный сорт ириса: {name!r}") from None
