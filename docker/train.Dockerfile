# Образ обучения: стадии train → evaluate → export, затем выпуск версии (publish).
# Данные подключаются снаружи (data/split). Результат:
#   /app/models — рабочие файлы стадий (в Compose — том models);
#   $MODEL_DIR/$MODEL_VERSION — выпущенная версия: model.onnx + metadata.json
#   (только если задана MODEL_VERSION, например -e MODEL_VERSION=v1).
# Необязательные переменные: MLFLOW_TRACKING_URI, GIT_COMMIT, TRAIN_<ПАРАМЕТР> (TRAIN_HIDDEN=16).
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/

# UV_NO_CACHE: не оставлять в образе кэш скачанных пакетов (для torch это сотни МБ)
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# 1. Зависимости: самый тяжёлый слой (torch). Пересобирается, только если
#    изменились pyproject.toml или uv.lock. Группа tracking — клиент MLflow:
#    при заданном MLFLOW_TRACKING_URI стадия train записывает run на сервер.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-default-groups --group tracking

# 2. Код и параметры меняются часто — этот слой лёгкий.
COPY README.md params.yaml ./
COPY src ./src
RUN uv sync --locked --no-default-groups --group tracking

# Запуск с --user "$(id -u):$(id -g)": файлы на хосте получат вашего владельца, а не root.
# Такому пользователю нужны права на запись в рабочие каталоги и свой HOME.
RUN mkdir -p /app/models /artifacts && chmod a+rwx /app /app/models /artifacts

# GIT_PYTHON_REFRESH: в образе нет git — MLflow не будет писать об этом длинные предупреждения
ENV PATH="/app/.venv/bin:$PATH" \
    GIT_PYTHON_REFRESH=quiet \
    HOME=/tmp \
    MODEL_DIR=/artifacts
CMD ["sh", "-c", "python -m iris_mlops.stages.train && python -m iris_mlops.stages.evaluate && python -m iris_mlops.stages.export && python -m iris_mlops.publish"]
