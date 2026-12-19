# iris-mlops

Учебный проект по курсу MLOps: на **одной маленькой задаче** — классификация ирисов
крошечной нейросетью на PyTorch, обучение за секунды на CPU — пройден весь путь модели:
от версии данных до сервиса в Kubernetes и оркестрации в Airflow.

## Как устроен проект

```text
               данные                     обучение                       выпуск               работа
 ┌─────────────────────────┐  ┌──────────────────────────────┐  ┌───────────────────┐  ┌──────────────────┐
 │ iris.csv (сеть)         │  │ prepare → split → train      │  │ ONNX + паритет    │  │ FastAPI + ONNX   │
 │ DVC: версия, S3 RustFS  │─▶│ evaluate (accuracy)          │─▶│ artifacts/vN/     │─▶│ /health /predict │
 │ params.yaml             │  │ MLflow: параметры, метрики   │  │  model.onnx       │  │ ключ API         │
 └─────────────────────────┘  └──────────────────────────────┘  │  metadata.json    │  └──────────────────┘
                                                                └───────────────────┘
 Где выполняется:  локально (uv, dvc repro) · Docker / Compose · Job в Kubernetes · DAG в Airflow
 Доставка сервиса: Docker → Kubernetes (kind) → Helm-чарт с окружениями stage и production
 Проверки:         ruff, ty, pytest (71 тест, покрытие 97%) — локально и в GitHub Actions
```

Главные решения:

- **Одна модель — один формат выпуска.** Где бы ни шло обучение (локально, в контейнере,
  в Job кластера, в DAG Airflow), результат — каталог версии `vN/` с `model.onnx` и
  `metadata.json` (accuracy, параметры, md5, коммит). Версия неизменяема: повторный выпуск
  с тем же именем отклоняется.
- **Сервис не знает про обучение.** Образ сервиса — только FastAPI и onnxruntime (310 МБ,
  без torch); версию модели выбирает переменная `MODEL_PATH`.
- **Секреты не в Git.** Ключи S3 — в `.env` и `.dvc/config.local`, ключ API — в Secret
  Kubernetes, созданном командой.
- **Воспроизводимость.** `uv.lock`, DVC-версия данных, фиксированный seed: модель, обученная
  в Docker, в Job Kubernetes и в Airflow, даёт одинаковые предсказания и accuracy 0.9778.

## Структура

```text
src/iris_mlops/      код: данные, модель, обучение, ONNX, выпуск версии, сервис
  stages/            стадии конвейера (prepare, split, train, evaluate, export) — их зовут DVC и Airflow
  experiments/       MLflow: запуски, артефакты, autolog, поиск
  registry/          MLflow Model Registry: регистрация, alias, загрузка
tests/               pytest: 71 тест
dvc.yaml, params.yaml  конвейер DVC и его параметры
docker/              образы serve, train, mlflow, airflow, CUDA-проверка
compose.yaml         MLflow + обучение + сервис
compose.airflow.yaml Airflow standalone
k8s/                 манифесты: kind-кластер, Deployment, Service, ConfigMap, PVC, Job
helm/iris/           Helm-чарт: сервис, обучение, HPA, helm test; values для stage и production
dags/                DAG Airflow: iris_pipeline, iris_data_check
.github/workflows/   CI: lint → test (3.12, 3.13) → docker
debug/               примеры отладки и профилирования PyTorch
homework/hwNN/       отчёты по каждому ДЗ
```

## Быстрый старт

```bash
uv sync                          # окружение со всеми группами зависимостей
uv run pytest -q                 # 71 тест
uv run ruff check . && uv run ruff format --check . && uv run ty check src tests
scripts/rustfs_up.sh             # локальное S3 (ключи — в .env, см. .env.example)
uv run dvc pull                  # данные нужной версии
uv run dvc repro                 # конвейер: prepare → split → train → evaluate → export
```

Группы зависимостей (`pyproject.toml`): основные (torch, onnx, onnxruntime, pyyaml),
`tracking` (MLflow), `serve` (FastAPI, uvicorn), `dev` (DVC, pytest, ruff, ty), `lightning`.
Образы ставят только нужные группы.

## Запуск по частям

**Эксперименты.** `dvc exp run -S` меняет параметр из `params.yaml` для одного эксперимента,
`MLFLOW_TRACKING_URI` включает запись обучения в MLflow:

```bash
MLFLOW_TRACKING_URI=sqlite:///mlflow.db uv run dvc exp run -S train.hidden=16
uv run dvc exp show
```

**Сервис в Docker** (модель — `models/model.onnx` из DVC):

```bash
docker build -f docker/serve.Dockerfile -t iris-serve:0.3 .
docker run -d --name iris-api -p 127.0.0.1:8000:8000 -v "$PWD/models:/models:ro" iris-serve:0.3
curl -sS -X POST http://127.0.0.1:8000/predict -H 'Content-Type: application/json' \
  -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

**MLflow, обучение и сервис** одной командой:

```bash
GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build
# MLflow: http://127.0.0.1:5000, сервис: http://127.0.0.1:8000/docs
docker compose down
```

**Версии модели.** Обучение в контейнере выпускает `artifacts/<версия>/`, сервис выбирает версию:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/data/split:/app/data/split:ro" \
  -v "$PWD/artifacts:/artifacts" -e MODEL_VERSION=v2 -e TRAIN_HIDDEN=16 iris-train:0.3
docker run -d --name iris-api -p 127.0.0.1:8000:8000 -v "$PWD/artifacts:/models:ro" \
  -e MODEL_PATH=/models/v2 iris-serve:0.3
```

**Kubernetes (kind)** — манифесты из `k8s/`:

```bash
kind create cluster --name iris --config k8s/kind-config.yaml
kind load docker-image iris-serve:0.3 --name iris
kind load docker-image iris-train:0.3 --name iris --nodes iris-worker,iris-worker2
kubectl create namespace stage
kubectl create configmap iris-data -n stage --from-file=data/split/
kubectl apply -f k8s/pvc.yaml -f k8s/train-job.yaml -n stage
kubectl wait -n stage --for=condition=complete job/iris-train --timeout=300s
KEY=$(openssl rand -hex 16)
kubectl create secret generic iris-serve-secret -n stage --from-literal=.api-key="$KEY"
kubectl apply -f k8s/configmap.yaml -f k8s/deployment.yaml -f k8s/service.yaml -n stage
kubectl port-forward svc/iris-serve -n stage 8080:80   # /predict — с заголовком X-API-Key: $KEY
```

**Helm** — то же одним чартом, окружение задаёт файл значений:

```bash
kubectl create namespace production
kubectl create secret generic iris-serve-secret -n production --from-literal=.api-key="$(openssl rand -hex 16)"
helm upgrade --install iris helm/iris -n production -f helm/iris/values-production.yaml \
  --set-file train.data.train=data/split/train.csv --set-file train.data.test=data/split/test.csv
helm test iris -n production
```

**Airflow** — конвейер как DAG, http://localhost:8080:

```bash
GIT_COMMIT=$(git rev-parse --short HEAD) docker compose -f compose.airflow.yaml up -d --build
docker exec iris-airflow-airflow-1 airflow dags unpause iris_pipeline
docker exec iris-airflow-airflow-1 airflow dags trigger iris_pipeline -c '{"model_version": "v5"}'
docker compose -f compose.airflow.yaml down   # история и логи остаются в томах
```

**CI.** GitHub Actions на каждый push в `main` и `pshestun/**` и на каждый PR:
ruff и ty → pytest (Python 3.12 и 3.13, покрытие ≥ 90%) → сборка образов serve и train
с тегом коммита.

## API сервиса

| Метод | Ответ |
|---|---|
| `GET /health` | `status`, путь и md5 модели, `metadata.json` версии, `auth`: `api-key` или `off` |
| `POST /predict` `{"features": [4 числа]}` | `class`, `probabilities`, `model_version`, `model_md5` |

Если задан `API_KEY_FILE`, `/predict` требует заголовок `X-API-Key` с содержимым этого
файла (сравнение через `hmac.compare_digest`); файл читается на каждый запрос, поэтому
смена ключа не требует перезапуска.

## ДЗ

| ДЗ | Тема | Что в проекте | Отчёт |
|---|---|---|---|
| 1 | uv, ruff, ty — каркас проекта | `pyproject.toml`, `src/iris_mlops/` | [hw01](homework/hw01/README.md) |
| 2 | Git: ветки, коммиты, Pull Request | история веток и PR | [hw02](homework/hw02/README.md) |
| 3 | DVC: версионирование данных, пайплайн, S3 | `data/*.dvc`, `dvc.yaml`, `params.yaml` | [hw03](homework/hw03/README.md) |
| 4 | pytest: тесты, фикстуры, покрытие, monkeypatch | `tests/` | [hw04](homework/hw04/README.md) |
| 5 | MLflow: трекинг экспериментов, PyTorch | `model.py`, `experiments/` | [hw05](homework/hw05/README.md) |
| 6 | DVC experiments, отладка и профилирование Torch | `dvc exp`, `tracking.py`, `debug/` | [hw06](homework/hw06/README.md) |
| 7 | Model Registry, ONNX, проверка паритета | `onnx_export.py`, `registry/`, `parity.json` | [hw07](homework/hw07/README.md) |
| 8 | Docker: образы train и serve | `docker/`, `serve.py` | [hw08](homework/hw08/README.md) |
| 9 | Docker Compose: MLflow, обучение, сервис | `compose.yaml` | [hw09](homework/hw09/README.md) |
| 10 | Docker в ML: CUDA, версии модели, выбор версии | `docker/cuda/`, `publish.py`, `artifacts/vN/` | [hw10](homework/hw10/README.md) |
| 11 | Kubernetes (kind): Pod, Deployment, Service, откат | `k8s/` | [hw11](homework/hw11/README.md) |
| 12 | ConfigMap, Secret, PVC, обучение Job в кластере | `k8s/configmap.yaml`, `pvc.yaml`, `train-job.yaml` | [hw12](homework/hw12/README.md) |
| 13 | CI: GitHub Actions | `.github/workflows/ci.yml` | [hw13](homework/hw13/README.md) |
| 14 | Helm-чарт: stage и production, helm test | `helm/iris/` | [hw14](homework/hw14/README.md) |
| 15 | Airflow: конвейер как DAG, проверка качества, расписание | `dags/`, `compose.airflow.yaml` | [hw15](homework/hw15/README.md) |

Каждое ДЗ — цепочка веток `pshestun/<направление>/<вариация>/<подвариация>`: каждая
следующая ветка начинается от предыдущей, последняя ветка ДЗ — отчёт. Так по истории видно,
в каком порядке и какими шагами строился проект.

## Стек

Python 3.12 · uv · ruff · ty · PyTorch · DVC · RustFS (S3) · MLflow · pytest · ONNX ·
onnxruntime · FastAPI · Docker · Docker Compose · Kubernetes (kind) · Helm ·
GitHub Actions · Apache Airflow
