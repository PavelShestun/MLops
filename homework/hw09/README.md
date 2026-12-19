# ДЗ 9: Docker Compose — MLflow, обучение и сервис одной командой

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/compose/mlflow/server` | образ сервера MLflow `docker/mlflow.Dockerfile` |
| `pshestun/compose/train/job` | обучение в контейнере пишет run в MLflow; хэш коммита через `GIT_COMMIT` |
| `pshestun/compose/stack/up` | `compose.yaml`: mlflow → train → serve |
| `pshestun/compose/stack/report` | этот отчёт |

## Стек

```
mlflow ──(healthy)──▶ train ──(завершился с кодом 0)──▶ serve
  │ том mlflow-data      │ пишет run в MLflow            │ читает модель
  │                      └─ кладёт модель в том models ──┘ (только чтение)
```

| Сервис | Образ | Что делает | Порт на хосте |
|---|---|---|---|
| `mlflow` | `iris-mlflow:0.1` (934 МБ) | сервер трекинга: SQLite и артефакты в томе `mlflow-data` | `127.0.0.1:5000` |
| `train` | `iris-train:0.2` (2.05 ГБ) | разовая задача: train → evaluate → export | — |
| `serve` | `iris-serve:0.1` (310 МБ) | FastAPI + ONNX Runtime, модель из тома `models` | `127.0.0.1:8000` |

`depends_on` задаёт порядок запуска с условием:

- `train` ждёт `service_healthy` у `mlflow` — пока его healthcheck (`/health` раз в 5 с)
  не прошёл, обучение не начинается и не падает на недоступном сервере;
- `serve` ждёт `service_completed_successfully` у `train` — сервис стартует только с готовой
  моделью. Упади обучение, `serve` не запустится вовсе.

## Запуск

```bash
GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build
docker compose ps -a
docker compose logs train
docker compose down          # контейнеры и сеть удаляются, тома остаются
docker compose down -v       # удалить и тома: runs MLflow и модель
```

```text
✔ Container iris-mlflow-1 Healthy
✔ Volume iris_models      Created
✔ Container iris-train-1  Exited
✔ Container iris-serve-1  Started

iris-mlflow-1   Up 9 minutes (healthy)      127.0.0.1:5000->5000/tcp
iris-serve-1    Up 12 seconds (healthy)     127.0.0.1:8000->8000/tcp
iris-train-1    Exited (0) 12 seconds ago
```

```text
train: TrainConfig(lr=0.1, epochs=100, hidden=4, batch_size=16, seed=42), loss 0.677 → 0.049
train: MLflow run 843d49d354714bd3a3f2ba90e346fc56
evaluate: {'accuracy': 0.9778, 'n_test': 45}
export: models/model.onnx (6576 байт), parity {... 'passed': True}
```

`/predict [6.7, 3.0, 5.2, 2.3]` → `virginica`, 0.9991; md5 модели `874ee170…` — та же,
что получилась в контейнере обучения в ДЗ 8.

## Что Compose делает за нас

| Руками (ДЗ 8) | В Compose |
|---|---|
| `docker network create …` | сеть `iris_default` создаётся сама |
| `--network-alias`, IP-адреса | сервисы находят друг друга по имени: `http://mlflow:5000` |
| `docker volume create iris-models` | тома `iris_mlflow-data`, `iris_models` из раздела `volumes:` |
| длинные `docker run -v … -p … -e …` | всё описано в `compose.yaml` |
| следить, кто стартует первым | `depends_on` с условиями |

Имена получают префикс проекта (`name: iris`), поэтому `iris_models` из Compose и
`iris-models` из ДЗ 8 — два разных тома.

Проверка сети изнутри сервиса:

```bash
docker compose exec serve python -c "import urllib.request as u; print(u.urlopen('http://mlflow:5000/health').read())"
# b'OK'
```

## Что пришлось решить

- **MLflow отвечал 403** на запросы из `train`: `Invalid Host header - possible DNS rebinding
  attack detected`. Сервер принимает только известные заголовки `Host` (по умолчанию localhost
  и частные IP), а `train` приходит с `Host: mlflow:5000`. Решение —
  `MLFLOW_SERVER_ALLOWED_HOSTS: "mlflow:5000,localhost:*,127.0.0.1:*"`. Список заменяет
  стандартный, поэтому localhost для браузера указан явно. Чужой `Host: evil.com` — по-прежнему 403.
- **В образе нет git**, и `git rev-parse` упал бы с `FileNotFoundError`. Теперь
  `tracking.git_commit()` сначала берёт переменную `GIT_COMMIT`, а без git возвращает
  `unknown` (2 новых теста). Compose подставляет её из окружения: `${GIT_COMMIT:-unknown}`.
- **Шум GitPython**: MLflow сам пытается прочитать git и печатал три длинных предупреждения —
  в образе train задано `GIT_PYTHON_REFRESH=quiet`.
- Образ train вырос с 1.31 до 2.05 ГБ: в него добавлена группа `tracking` (клиент MLflow тянет
  pandas, pyarrow, scipy, scikit-learn).
- Версия сервера MLflow берётся из того же `uv.lock`, что и клиент (3.18.2), — сервер и клиент
  не разъедутся.

## Тома переживают `down`

После `docker compose down` контейнеры и сеть удалены, тома `iris_mlflow-data` и
`iris_models` остались. Повторный `docker compose up -d` снова запустил `train`, и в MLflow
стало два run:

| run | `git_commit` | Как запускали |
|---|---|---|
| `843d49d3…` | `1831afe` | `GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up` |
| `a6062576…` | `unknown` | `docker compose up` без переменной — сработало значение по умолчанию |

Второй run показывает, зачем нужна переменная: без неё в MLflow не видно, каким кодом
обучена модель.

## Проверки

`uv run pytest -q` — 59 тестов, покрытие 97%.
