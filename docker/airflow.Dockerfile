# Airflow + отдельное окружение проекта (ДЗ 15).
#   docker compose -f compose.airflow.yaml up -d --build
# У Airflow свои зависимости, у модели свои (torch, onnx): смешивать их в одном окружении
# нельзя — версии конфликтуют. Поэтому проект живёт в /opt/iris/.venv, а задачи DAG
# запускают стадии интерпретатором $IRIS_PYTHON, а не Python самого Airflow.
FROM apache/airflow:3.1.5

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /bin/

# Каталоги, куда пишет пользователь контейнера (в compose — ваш uid и группа 0):
# база истории Airflow и окружение проекта. Группе root — права на запись.
USER root
RUN install -d -o airflow -g root -m 2775 /opt/iris /opt/airflow/db
USER airflow

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/iris/.venv

WORKDIR /opt/iris
COPY pyproject.toml uv.lock ./
# только основные зависимости (torch, onnx, onnxruntime, pyyaml) — без MLflow, FastAPI, dev
RUN uv sync --locked --no-install-project --no-default-groups

COPY params.yaml ./
COPY src ./src

ENV IRIS_HOME=/opt/iris \
    IRIS_PYTHON=/opt/iris/.venv/bin/python \
    MODEL_DIR=/opt/iris/artifacts

WORKDIR /opt/airflow
