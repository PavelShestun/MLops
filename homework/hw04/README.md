# ДЗ 4: тестирование с pytest

## Ветки

| Ветка | Что сделано | Тема практики |
|---|---|---|
| `pshestun/test/pytest/setup` | pytest и pytest-cov, `testpaths`, тесты меток классов | обнаружение тестов, `assert`, `parametrize`, `pytest.raises` |
| `pshestun/test/tdd/accuracy` | `metrics.accuracy` через Red → Green → Refactor, стадия `evaluate` использует её | TDD |
| `pshestun/test/units/transforms` | `make_batches`, `standardize` | батчи, преобразование данных, фикстура, `pytest.approx` |
| `pshestun/test/stages/fixtures` | `conftest.py` с мини-проектом во временной папке, тесты `prepare` и `split` | общие фикстуры, `tmp_path`, `monkeypatch.chdir` |
| `pshestun/test/mock/monkeypatch` | загрузка данных вынесена в `iris_mlops.download`, сеть в тестах подменена | `monkeypatch.setattr` |
| `pshestun/test/coverage/report` | тесты `train`, `evaluate` и CLI, настройки coverage, этот отчёт | покрытие, `capsys` |

## TDD: accuracy

Каждый шаг — отдельный коммит:

1. **Red** — тест `accuracy(8, 10) == 0.8`; модуля нет → `ModuleNotFoundError` при сборе.
2. **Green** — `return correct / total`.
3. **Red** — тест `accuracy(0, 0) == 0.0` → `ZeroDivisionError`.
4. **Green** — проверка `total == 0`, docstring.
5. **Refactor** — `evaluate` вызывает `accuracy`; `dvc repro` перезапустил только
   `evaluate`, `dvc metrics diff` пуст — поведение не изменилось.

## Фикстуры и подмены

- `dataset` в `test_transforms.py` — общий список для тестов батчей.
- `project_dir` в `tests/conftest.py` — 12 строк сырых данных (с одним дубликатом)
  и `params.yaml` во временной папке `tmp_path`; `monkeypatch.chdir` переводит тест туда,
  поэтому стадии с относительными путями не трогают настоящий проект.
- `monkeypatch.setattr(download, "fetch", fake_fetch)` — тест загрузки не ходит в интернет;
  второй тест проверяет, что HTML вместо CSV отклоняется.
- `capsys` перехватывает вывод CLI. Такой тест поймал бы потерю `v0.1` в ДЗ 2.

## Покрытие

```bash
uv run pytest --cov
```

| Набор тестов | Тестов | Покрытие |
|---|---:|---:|
| без `test_model.py` и `test_cli.py` | 27 | 72% — `train`, `evaluate` 0%, CLI 50% |
| все | 33 | 99% |

Непокрыты только строки реального сетевого запроса в `download.fetch` — в тестах он
намеренно подменён. Блоки `if __name__ == "__main__":` исключены в `[tool.coverage.report]`.
Высокое покрытие означает, что строки выполнялись, но не что все случаи проверены:
качество задают входные данные и `assert`.

## Как запустить

```bash
uv run pytest                 # все тесты
uv run pytest -v tests/test_labels.py
uv run pytest --cov           # с отчётом о покрытии
```
