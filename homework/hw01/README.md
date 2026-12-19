# ДЗ 1: каркас проекта — uv, ruff, ty

## Что сделано

- Проект `iris-mlops` создан командой `uv init --package --python 3.12`: src-раскладка
  (`src/iris_mlops/`), консольная команда `iris-mlops` через `[project.scripts]`.
- Версия Python зафиксирована в `.python-version`, точные версии пакетов — в `uv.lock`.
- В dev-зависимости добавлены **ruff** (линтер и форматтер) и **ty** (проверка типов).
  Они нужны только при разработке и не попадут в сервисный образ.
- Модуль `labels.py` — названия классов Iris и функция `class_name()` с аннотациями типов.

## Ветки

| Ветка | Что в ней |
|---|---|
| `pshestun/setup/uv/init` | инициализация uv-проекта, модуль labels, CLI |
| `pshestun/setup/lint/ruff` | ruff, его правила и исправление найденной ошибки E501 |
| `pshestun/setup/types/ty` | ty и этот отчёт |

## Что нашли инструменты

`ruff check .` нашёл строку длиннее 100 символов (E501) в `labels.py` — исправлено
выносом выражения в переменную. `ty check src` ошибок не нашёл; если вызвать
`class_name("2")`, ty сообщит о несовпадении типа `str` с ожидаемым `int` ещё до запуска.

## Как проверить

```bash
uv sync
uv run iris-mlops
uv run ruff check . && uv run ruff format --check .
uv run ty check src
```
