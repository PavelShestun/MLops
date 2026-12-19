"""Загрузка исходного датасета Iris из сети."""

import hashlib
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv"
EXPECTED_HEADER = "sepal_length,sepal_width,petal_length,petal_width,species"


def fetch(url: str) -> bytes:
    """Скачать содержимое по URL. Единственное место, где код ходит в сеть."""
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def download_iris(target: Path, url: str = URL) -> str:
    """Скачать CSV, проверить заголовок, сохранить в target и вернуть md5."""
    content = fetch(url)
    header = content.decode().splitlines()[0]
    if header != EXPECTED_HEADER:
        raise ValueError(f"Неожиданный заголовок CSV: {header!r}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return hashlib.md5(content).hexdigest()
