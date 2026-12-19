"""capsys перехватывает stdout: проверяем, что печатает CLI iris-mlops.

Такой тест поймал бы потерю `v0.1` при разрешении конфликта в ДЗ 2.
"""

from iris_mlops import main


def test_cli_greeting(capsys):
    main()
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("Привет, MLOps v0.1!")
    assert "setosa, versicolor, virginica" in out
    assert "Номер класса Versicolor — 1" in out
