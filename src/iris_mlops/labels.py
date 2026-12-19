"""Метки классов датасета Iris."""

CLASS_NAMES: tuple[str, ...] = ("setosa", "versicolor", "virginica")


def class_name(index: int) -> str:
    """Вернуть название сорта ириса по номеру класса 0..2."""
    if not 0 <= index < len(CLASS_NAMES):
        raise ValueError(f"Номер класса должен быть от 0 до {len(CLASS_NAMES) - 1}, получено {index}")
    return CLASS_NAMES[index]
