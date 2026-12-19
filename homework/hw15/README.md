# ДЗ 15: Apache Airflow — конвейер как DAG, проверка качества и расписание

Стадии из `dvc.yaml` запускает Airflow: порядок, повторы, параметры, история запусков
и логи — в одном интерфейсе. Результат — версия модели в `artifacts/vN/`, та же, что
выпускали контейнер (ДЗ 10), Job в Kubernetes (ДЗ 12) и Helm-чарт (ДЗ 14).

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/airflow/stand/compose` | образ `iris-airflow:0.1` (Airflow 3.1.5 + окружение проекта), `compose.airflow.yaml` |
| `pshestun/airflow/dag/pipeline` | DAG `iris_pipeline`: данные → стадии → проверка качества → выпуск версии |
| `pshestun/airflow/dag/schedule` | DAG `iris_data_check`: ежедневная сверка источника данных с DVC, `catchup` |
| `pshestun/airflow/dag/report` | этот отчёт и итоговый README проекта |

## Стенд

Практика запускает `apache/airflow:3.1.5 standalone` одним `docker run`. Здесь то же в
`compose.airflow.yaml`, с тремя отличиями:

| Что | Зачем |
|---|---|
| образ поверх `apache/airflow:3.1.5` с отдельным `/opt/iris/.venv` (torch, onnx) | у Airflow свои зависимости, у модели свои; задачи зовут `$IRIS_PYTHON`, а не Python Airflow |
| `user: "${AIRFLOW_UID:-1000}:0"` | выпущенные версии в `./artifacts` принадлежат вам, а не uid 50000 |
| тома `airflow-db` и `airflow-logs` | история запусков и логи переживают `docker compose down` |

```text
iris-airflow   0.1   3.37GB
Up 34 seconds (healthy)   127.0.0.1:8080->8080/tcp
965.6MiB / 4.804GiB
3.1.5 · 2.16.0+cpu · uid=1000(default) gid=0(root)
```

- Healthcheck — `GET /api/v2/monitor/health`; `healthy` через ~35 с после старта.
- Повторная сборка взяла все слои из кэша — образ уже собирался при подготовке ДЗ.
- `AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL=30`: новый файл в `dags/` появляется в списке
  за 30–40 с (по умолчанию — до 5 минут).
- Порт только на `127.0.0.1`: режим `SIMPLE_AUTH_MANAGER_ALL_ADMINS` пускает всех без пароля.

## DAG iris_pipeline

```text
make_workdir → download → check_data → prepare → split → train ─┬─ evaluate ─┬─ read_metrics → quality_gate ─┬─ publish
                                                                └─ export ───┘                               └─ reject
```

| Приём Airflow | Где |
|---|---|
| BashOperator | стадии: `cd <каталог запуска> && $IRIS_PYTHON -m iris_mlops.stages.<стадия>` |
| TaskFlow `@task` | `make_workdir`, `check_data`, `read_metrics`, `reject` |
| XCom | путь каталога запуска, md5 данных (последняя строка вывода `download`), метрики |
| параллельные задачи | `evaluate` и `export` после `train`, `read_metrics` ждёт обе |
| `@task.branch` | `quality_gate`: `publish`, если accuracy ≥ `min_accuracy` и ONNX совпал с PyTorch, иначе `reject` |
| `Param` | `model_version`, `hidden`, `min_accuracy` — форма Trigger или `-c '{…}'` |
| `retries` | 1 для всех задач, у `publish` — 0: версия неизменяема, повтор ничего не даст |

Каждый запуск работает в своём каталоге `/tmp/iris-runs/<run_id>`, поэтому запуски не
мешают друг другу. По XCom идут только маленькие значения, файлы лежат в каталоге —
как советует практика для больших данных.

`check_data` сверяет md5 скачанного файла с `data/raw/iris.csv.dvc`
(`013d0da08d6506664ce640459139176b`): если источник изменился, конвейер остановится до
обучения.

### Три запуска

```text
ok_v4   {"model_version": "v4"}
        make_workdir … train, evaluate, export, read_metrics, quality_gate — success
        reject — skipped, publish — success
        artifacts/v4/metadata.json: accuracy 0.9778, hidden 4, git_commit a8999ce

low_v5  {"model_version": "v5", "hidden": 16, "min_accuracy": 0.97}
        quality_gate=success  publish=skipped  reject=success
        версия не выпущена: accuracy 0.9556 < 0.97

dup_v4  {"model_version": "v4"}
        quality_gate=success  reject=skipped  publish=failed (одна попытка)
        publish: версия v4 уже есть в /opt/iris/artifacts — нужна новая MODEL_VERSION
```

- `ls artifacts` → `v1 v2 v4`: `v5` не выпущена, `v4` не перезаписана.
- **Модель из Airflow работает в сервисе:** `iris-serve:0.3` с `MODEL_PATH=/models/v4`
  ответил `virginica`, вероятности `0.0 / 0.0009 / 0.9991` — те же, что у v1 (ДЗ 10–14).
  md5 файла другой (`66f11e92…` против `874ee170…`): в ONNX записываются пути, при которых
  шла экспортация, а веса и предсказания совпадают.
- `hidden=16` снова дал 0.9556 — то же переобучение, что в ДЗ 10; теперь его не пропускает
  `quality_gate`.

## DAG iris_data_check: расписание и catchup

`schedule="@daily"`, `start_date=2026-12-17`, `catchup=True`, `max_active_runs=1`.
Задача скачивает источник и сравнивает md5 с DVC; `retries: 2` — на случай сбоя сети.

```text
scheduled__2026-12-17T00:00:00+00:00 success
scheduled__2026-12-18T00:00:00+00:00 success
scheduled__2026-12-19T00:00:00+00:00 success
2026-12-17: md5 источника 013d0da08d6506664ce640459139176b, в DVC 013d0da08d6506664ce640459139176b
2026-12-18: …
2026-12-19: …
```

- Сразу после включения планировщик создал запуски за пропущенные дни — тип `scheduled`,
  а не `manual`. Все выполнились за минуту, но у каждого своя логическая дата `{{ ds }}`.
- В логах строка встречается дважды: сначала Airflow печатает команду (`Running command:`)
  уже с подставленной датой, но ещё с `$md5`, потом — её вывод с вычисленным md5.
- После проверки DAG поставлен на паузу, чтобы не плодить ежедневные запуски.

## История переживает пересоздание

```text
docker compose -f compose.airflow.yaml down && … up -d
dup_v4 failed · low_v5 success · ok_v4 success
```

В практике база и логи жили в слое контейнера и пропадали вместе с ним; здесь они в томах.

Мелочь CLI: `airflow dags unpause` / `pause` печатают `is_paused` **до** изменения —
поэтому после `unpause` в выводе `True`.

## Проверки

`uv run ruff check dags` и `ruff format --check` — без замечаний (CI проверяет и `dags/`);
`airflow dags list-import-errors` — `No data found`; `uv run pytest -q` — 71 тест.
