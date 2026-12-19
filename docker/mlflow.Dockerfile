# Сервер MLflow: та же версия, что у клиента в проекте (группа tracking в uv.lock).
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --only-group tracking

FROM python:3.12-slim
COPY --from=builder /app/.venv /app/.venv
RUN useradd --create-home --uid 10001 mlflow \
    && mkdir /mlflow && chown mlflow /mlflow
USER mlflow
ENV PATH="/app/.venv/bin:$PATH"

# /mlflow — точка монтирования тома: база runs (SQLite) и файлы артефактов.
VOLUME /mlflow
EXPOSE 5000
CMD ["mlflow", "server", \
     "--host", "0.0.0.0", "--port", "5000", \
     "--backend-store-uri", "sqlite:////mlflow/mlflow.db", \
     "--artifacts-destination", "/mlflow/artifacts"]
