# Образ обучения: стадии train → evaluate → export.
# Данные подключаются снаружи (data/split), результат пишется в /app/models (том).
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/

# UV_NO_CACHE: не оставлять в образе кэш скачанных пакетов (для torch это сотни МБ)
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# 1. Зависимости: самый тяжёлый слой (torch). Пересобирается, только если
#    изменились pyproject.toml или uv.lock. Без групп dev/tracking/serve/lightning.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-default-groups

# 2. Код и параметры меняются часто — этот слой лёгкий.
COPY README.md params.yaml ./
COPY src ./src
RUN uv sync --locked --no-default-groups

ENV PATH="/app/.venv/bin:$PATH"
CMD ["sh", "-c", "python -m iris_mlops.stages.train && python -m iris_mlops.stages.evaluate && python -m iris_mlops.stages.export"]
