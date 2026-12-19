"""iris-mlops — учебный проект по MLOps: классификация ирисов на PyTorch."""

from iris_mlops.labels import CLASS_NAMES, class_index, class_name

__all__ = ["CLASS_NAMES", "class_index", "class_name", "main"]


def main() -> None:
    """Точка входа CLI `iris-mlops` (см. [project.scripts] в pyproject.toml)."""
    print("Привет, MLOps v0.1! Классы ирисов:", ", ".join(CLASS_NAMES))
    print("Класс №2 —", class_name(2))
    print("Номер класса Versicolor —", class_index("Versicolor"))
