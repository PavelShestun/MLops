"""Скачать исходный датасет Iris в data/raw/iris.csv.

Это не стадия пайплайна: исходные данные появляются один раз и дальше
версионируются через `dvc add`, а не пересоздаются командой.
"""

import hashlib
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv"
TARGET = Path("data/raw/iris.csv")


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=30) as response:
        content = response.read()
    TARGET.write_bytes(content)
    rows = content.decode().count("\n") - 1
    print(f"Сохранено {TARGET}: {rows} строк, md5 {hashlib.md5(content).hexdigest()}")


if __name__ == "__main__":
    main()
