# iris-mlops

Учебный проект по курсу MLOps: на **одной маленькой задаче** (классификация ирисов
крошечной нейросетью на PyTorch, обучение за секунды на CPU) по очереди проходим все практики курса.

## Дорожная карта ДЗ

| ДЗ | Тема | Что появится в проекте | Статус |
|---|---|---|---|
| 1 | uv, ruff, ty — каркас проекта | `pyproject.toml`, `src/iris_mlops/` | ✅ |
| 2 | Git: ветки, коммиты, Pull Request | история веток и PR | ✅ |
| 3 | DVC: версионирование данных, пайплайн | `data/*.dvc`, `dvc.yaml`, `params.yaml` | ✅ |
| 4 | pytest: тесты, фикстуры, покрытие, monkeypatch | `tests/` | ✅ |
| 5 | MLflow: трекинг экспериментов, PyTorch | `model.py`, `experiments/` | ✅ |
| 6 | DVC experiments, отладка и профилирование Torch | `dvc exp`, `tracking.py`, `debug/` | ✅ |
| 7 | Model Registry, ONNX, проверка паритета | `onnx_export.py`, `registry/`, `parity.json` | ✅ |
| 8 | Docker: образы train и serve | `docker/`, `serve.py` (FastAPI) | ✅ |
| 9 | Docker Compose: MLflow, обучение, сервис | `compose.yaml` | ✅ |
| 10 | Docker в ML: CUDA, версии модели, выбор версии в сервисе | `docker/cuda/`, `publish.py`, `artifacts/vN/` | ✅ |
| 11 | Kubernetes (kind): Pod, Deployment, Service, откат | `k8s/` | ✅ |
| 12 | ConfigMap, Secret, PVC, обучение Job в кластере | `k8s/configmap.yaml`, `pvc.yaml`, `train-job.yaml` | ✅ |
| 13 | CI: GitHub Actions — ruff, ty, pytest на 3.12/3.13, сборка образов | `.github/workflows/ci.yml` | ✅ |
| 14 | Helm-чарт: окружения stage и production, обучение Job, helm test | `helm/iris/` | ✅ |
| 15 | Airflow: оркестрация пайплайна, итоговая документация | `dags/` | |

## Как запустить

```bash
uv sync                 # поставить зависимости в .venv
uv run iris-mlops       # CLI проекта
uv run ruff check .     # линтер
uv run ty check src     # проверка типов
```

Сервис в Docker (модель — `models/model.onnx` из DVC):

```bash
docker build -f docker/serve.Dockerfile -t iris-serve:0.1 .
docker run -d --name iris-api -p 127.0.0.1:8000:8000 -v "$PWD/models:/models:ro" iris-serve:0.1
curl -sS -X POST http://127.0.0.1:8000/predict -H 'Content-Type: application/json' \
  -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

Весь стек — MLflow, обучение и сервис — одной командой:

```bash
GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build
# MLflow: http://127.0.0.1:5000, сервис: http://127.0.0.1:8000/docs
docker compose down
```

Версии модели: обучение в контейнере выпускает `artifacts/<версия>/` (модель и `metadata.json`),
сервис выбирает версию переменной `MODEL_PATH`:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/data/split:/app/data/split:ro" \
  -v "$PWD/artifacts:/artifacts" -e MODEL_VERSION=v2 -e TRAIN_HIDDEN=16 iris-train:0.3
docker run -d --name iris-api -p 127.0.0.1:8000:8000 -v "$PWD/artifacts:/models:ro" \
  -e MODEL_PATH=/models/v2 iris-serve:0.2
```

Сервис в Kubernetes (kind):

```bash
kind create cluster --name iris --config k8s/kind-config.yaml
kind load docker-image iris-serve:0.3 --name iris
kind load docker-image iris-train:0.3 --name iris --nodes iris-worker,iris-worker2
kubectl create namespace stage
# обучение: данные — ConfigMap из файлов, модель v3 — на PVC
kubectl create configmap iris-data -n stage --from-file=data/split/
kubectl apply -f k8s/pvc.yaml -f k8s/train-job.yaml -n stage
kubectl wait -n stage --for=condition=complete job/iris-train --timeout=300s
# сервис: ключ API в Secret (в Git его нет), настройки в ConfigMap
KEY=$(openssl rand -hex 16)
kubectl create secret generic iris-serve-secret -n stage --from-literal=.api-key="$KEY"
kubectl apply -f k8s/configmap.yaml -f k8s/deployment.yaml -f k8s/service.yaml -n stage
kubectl port-forward svc/iris-serve -n stage 8080:80   # /predict — с заголовком X-API-Key: $KEY
```

То же одним чартом Helm — окружение задаёт файл значений:

```bash
kubectl create namespace production
kubectl create secret generic iris-serve-secret -n production --from-literal=.api-key="$(openssl rand -hex 16)"
helm upgrade --install iris helm/iris -n production -f helm/iris/values-production.yaml \
  --set-file train.data.train=data/split/train.csv --set-file train.data.test=data/split/test.csv
helm test iris -n production
```

Те же проверки GitHub Actions запускает на каждый push в `main` и `pshestun/**` и на каждый PR:
ruff и ty → pytest (Python 3.12 и 3.13, покрытие ≥ 90%) → сборка образов serve и train с тегом коммита.

Отчёты по каждому ДЗ — в `homework/hwNN/README.md`.

## Стек

Python 3.12 · uv · ruff · ty · PyTorch · DVC · MLflow · pytest · ONNX · FastAPI · Docker · Kubernetes (kind) · Helm · GitHub Actions · Airflow
