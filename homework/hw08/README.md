# ДЗ 8: Docker — образы обучения и сервиса

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/docker/deps/groups` | зависимости разложены по группам: основные, `tracking`, `serve`, `dev`, `lightning` |
| `pshestun/docker/serve/api` | HTTP-сервис FastAPI + ONNX Runtime, тесты |
| `pshestun/docker/train/image` | `.dockerignore`, образ обучения, именованный том с моделью |
| `pshestun/docker/serve/image` | образ сервиса: двухэтапная сборка, без torch, не root, `HEALTHCHECK` |
| `pshestun/docker/serve/report` | этот отчёт |

## Зависимости по ролям

| Где | Что | Кому нужно |
|---|---|---|
| `[project] dependencies` | torch, onnx, onnxscript, onnxruntime, pyyaml | стадии пайплайна, образ train |
| группа `tracking` | mlflow, matplotlib | эксперименты и реестр (ДЗ 5–7) |
| группа `serve` | fastapi, uvicorn[standard], onnxruntime | сервис, образ serve |
| группа `dev` | dvc, pytest, pytest-cov, ruff, ty, httpx2 | разработка и тесты |

`[tool.uv] default-groups` включает все группы, поэтому локально `uv sync` ставит всё,
как раньше. Образы выбирают явно: `--no-default-groups` (train) и `--only-group serve` (serve).

## Сервис

`src/iris_mlops/serve.py` импортирует только onnxruntime, numpy, fastapi и `iris_mlops.labels`.
Модель загружается один раз при старте (`lifespan`), путь — переменная `MODEL_PATH`.

| Запрос | Ответ |
|---|---|
| `GET /health` | `{"status":"ok","model":{"path":"models/model.onnx","md5":"6c157586…"}}` |
| `POST /predict {"features":[6.7,3.0,5.2,2.3]}` | `virginica`, вероятность 0.9991 |
| `POST /predict {"features":[1,2]}` | `422 Unprocessable Entity` — нужно ровно 4 числа |
| `GET /docs` | документация OpenAPI с формой для запросов |

md5 модели в `/health` совпадает с хэшем `models/model.onnx` в `dvc.lock` — по нему видно,
какую именно версию модели отдаёт сервис.

## Образы

```bash
docker build -f docker/train.Dockerfile -t iris-train:0.1 .
docker build -f docker/serve.Dockerfile -t iris-serve:0.1 .
```

| Образ | Размер | Внутри |
|---|---:|---|
| `iris-train:0.1` | 1.31 ГБ | python:3.12-slim + torch 2.16 CPU (212 МБ в архиве) + onnx + проект |
| `iris-serve:0.1` | 310 МБ | python:3.12-slim (120 МБ) + fastapi, uvicorn, onnxruntime, numpy |

- `.dockerignore` — белый список: в контекст сборки попадают только `pyproject.toml`,
  `uv.lock`, `README.md`, `params.yaml` и `src/` (1 МБ). `.venv`, `.git`, данные, модели и
  секреты Docker даже не читает.
- Сначала копируются `pyproject.toml` и `uv.lock` и ставятся зависимости, потом код.
  При правке кода тяжёлый слой с torch берётся из кэша.
- Первая версия serve весила 520 МБ: в образе оставались `uv` (42 МБ) и кэш скачанных
  пакетов. Двухэтапная сборка (`FROM … AS builder`) копирует в итоговый образ только `.venv`
  и код — 310 МБ. В train кэш отключён через `UV_NO_CACHE=1`: 2.31 → 1.31 ГБ.
- Сервис работает от пользователя `app` (uid 10001), а не root.
- `HEALTHCHECK` раз в 10 с запрашивает `/health` изнутри контейнера; `docker ps` показывает
  `Up … (healthy)`.

## Обучение в контейнере

```bash
docker volume create iris-models
docker run --rm -v "$PWD/data/split:/app/data/split:ro" -v iris-models:/app/models iris-train:0.1
```

```text
train: TrainConfig(lr=0.1, epochs=100, hidden=4, batch_size=16, seed=42), loss 0.677 → 0.049
evaluate: {'accuracy': 0.9778, 'n_test': 45}
export: models/model.onnx (6576 байт), parity {... 'max_abs_diff': 3.81e-06, 'passed': True}
```

- Данные подключены с хоста только для чтения (bind mount `:ro`), результат — в именованный
  том `iris-models`. `--rm` удаляет контейнер, том с моделью остаётся.
- `model.pt` из контейнера побайтно совпал с локальным (`82a88fb4…`): те же версии пакетов
  из `uv.lock`, тот же seed — та же модель на другой «машине».
- `model.onnx` отличается (`874ee170…` против `6c157586…`, 6576 против 6741 байт):
  экспортёр записывает в метаданные графа пути к исходникам (`/app/src/...` против
  `/home/.../src/...`). Веса и ответы одинаковые, отличается только служебная информация.

## Сервис в контейнере

```bash
docker run -d --name iris-api -p 127.0.0.1:8000:8000 -v iris-models:/models:ro iris-serve:0.1
```

| Проверка | Результат |
|---|---|
| `docker ps` | `Up 16 seconds (healthy)`, `127.0.0.1:8000->8000/tcp` |
| `/health` | md5 `874ee170…` — модель из тома, обученная в контейнере |
| `/predict [5.1,3.5,1.4,0.2]` | `setosa`, 1.0 |
| `whoami` в контейнере | `app` |
| `python -c "import torch"` | `ModuleNotFoundError` — torch в образе нет |
| `touch /models/x` | `Read-only file system` — модель подключена только для чтения |
| `docker logs` | запросы с `127.0.0.1` — это `HEALTHCHECK` изнутри, с `172.17.0.1` — с хоста через мост Docker |

Смена модели без пересборки образа: тот же `iris-serve:0.1` с `-v "$PWD/models:/models:ro"`
отдаёт модель из DVC — md5 `6c157586…`, как в `dvc.lock`.

`docker stop` оставляет контейнер в состоянии `Exited (0)`: его можно снова запустить
`docker start`, удаляет его только `docker rm`.

## Проверки

`uv run pytest -q` — 57 тестов.
