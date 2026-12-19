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
| 10 | Kubernetes (kind): Deployment, Service | `k8s/` | |
| 11 | ConfigMap, Secret, PVC | `k8s/configmap.yaml`, `secret` | |
| 12 | Helm-чарт | `helm/iris-chart/` | |
| 13 | CI/CD: GitHub Actions | `.github/workflows/ci.yml` | |
| 14 | Airflow: оркестрация пайплайна | `dags/` | |
| 15 | Финальный пайплайн и документация | итоговый README | |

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

Отчёты по каждому ДЗ — в `homework/hwNN/README.md`.

## Стек

Python 3.12 · uv · ruff · ty · PyTorch · DVC · MLflow · pytest · ONNX · FastAPI · Docker · Kubernetes (kind) · Helm · GitHub Actions · Airflow
