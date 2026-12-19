"""monkeypatch: подменяем сетевой вызов, чтобы тест не зависел от интернета."""

import pytest

from iris_mlops import download

FAKE_CSV = b"sepal_length,sepal_width,petal_length,petal_width,species\n5.1,3.5,1.4,0.2,setosa\n"


def fake_fetch(url):
    return FAKE_CSV


def test_download_iris_saves_file(monkeypatch, tmp_path):
    # Подменяем fetch в том модуле, где его ищет download_iris
    monkeypatch.setattr(download, "fetch", fake_fetch)
    target = tmp_path / "raw" / "iris.csv"

    md5 = download.download_iris(target)

    assert target.read_bytes() == FAKE_CSV
    assert len(md5) == 32


def test_download_iris_rejects_wrong_csv(monkeypatch, tmp_path):
    monkeypatch.setattr(download, "fetch", lambda url: b"<html>404 Not Found</html>")
    with pytest.raises(ValueError, match="Неожиданный заголовок"):
        download.download_iris(tmp_path / "iris.csv")
