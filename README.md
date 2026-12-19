# iris-mlops

Учебный проект по курсу MLOps: на **одной маленькой задаче** (классификация ирисов
крошечной нейросетью на PyTorch, обучение за секунды на CPU) по очереди проходим все практики курса.

Материалы курса лежат в `documents/` — папка в `.gitignore`, в репозиторий не попадает.

## Дорожная карта ДЗ

| ДЗ | Тема | Практика в `documents/` | Что появится в проекте | Статус |
|---|---|---|---|---|
| 1 | uv, ruff, ty — каркас проекта | — (только пример на GitHub) | `pyproject.toml`, `src/iris_mlops/` | ✅ |
| 2 | Git: ветки, коммиты, Pull Request | — (только пример на GitHub) | история веток и PR | |
| 3 | DVC: версионирование данных, пайплайн | `3_DVC` | `data/*.dvc`, `dvc.yaml`, `params.yaml` | |
| 4 | pytest: тесты, фикстуры, покрытие, monkeypatch | `4_pytest` | `tests/` | |
| 5 | MLflow: трекинг экспериментов | `5_mlflow` | `train.py` с логированием | |
| 6 | DVC experiments, отладка и профилирование Torch | `6_отладка_профилирование_Torch` | `dvc exp`, `torch.profiler` | |
| 7 | Model Registry, ONNX, проверка паритета | `7_model_registry_жизненный_цикл` | регистрация, `export_onnx.py` | |
| 8 | Docker: образы train и serve | `8_Docker` | `docker/`, `serve.py` (FastAPI) | |
| 9 | Docker Compose: MLflow + сервис | `10_final_Docker_in_ML` | `docker-compose.yml` | |
| 10 | Kubernetes (kind): Deployment, Service | `11_Kubernetes` | `k8s/` | |
| 11 | ConfigMap, Secret, PVC | `12_Kubernetes_ConfigMap_Secret` | `k8s/configmap.yaml`, `secret` | |
| 12 | Helm-чарт | `14_Helm` | `helm/iris-chart/` | |
| 13 | CI/CD: GitHub Actions | `13_CI_CD_GitLab_YAML` | `.github/workflows/ci.yml` | |
| 14 | Airflow: оркестрация пайплайна | `15_Apache_Airflow` | `dags/` | |
| 15 | Финальный пайплайн и документация | — | итоговый README | |

## Как запустить

```bash
uv sync                 # поставить зависимости в .venv
uv run iris-mlops       # CLI проекта
uv run ruff check .     # линтер
uv run ty check src     # проверка типов
```

Отчёты по каждому ДЗ — в `homework/hwNN/README.md`.

## Стек

Python 3.12 · uv · ruff · ty · PyTorch · DVC · MLflow · pytest · ONNX · FastAPI · Docker · Kubernetes (kind) · Helm · GitHub Actions · Airflow
