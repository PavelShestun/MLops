"""Скачать исходный датасет Iris в data/raw/iris.csv.

Это не стадия пайплайна: исходные данные появляются один раз и дальше
версионируются через `dvc add`, а не пересоздаются командой.
Логика — в iris_mlops.download, чтобы её можно было протестировать.
"""

from pathlib import Path

from iris_mlops.download import download_iris

TARGET = Path("data/raw/iris.csv")


def main() -> None:
    md5 = download_iris(TARGET)
    rows = len(TARGET.read_text().splitlines()) - 1
    print(f"Сохранено {TARGET}: {rows} строк, md5 {md5}")


if __name__ == "__main__":
    main()
