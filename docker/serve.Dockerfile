# Образ сервиса: FastAPI + ONNX Runtime, без PyTorch. Модель подключается томом.
# Двухэтапная сборка: uv и его кэш остаются в этапе builder, в итоговый образ
# попадают только готовое окружение .venv и код.

# --- этап 1: собрать окружение -------------------------------------------------
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app
# Только группа serve: fastapi, uvicorn, onnxruntime (+ их зависимости, numpy).
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --only-group serve

# --- этап 2: то, что поедет в прод ---------------------------------------------
FROM python:3.12-slim

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
# Пакет не устанавливается (в его зависимостях torch): код берётся из src через PYTHONPATH.
COPY src ./src

# Процесс сервиса — не root: меньше прав, если сервис взломают.
RUN useradd --create-home --uid 10001 app
USER app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/src \
    MODEL_PATH=/models/model.onnx
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
CMD ["uvicorn", "iris_mlops.serve:app", "--host", "0.0.0.0", "--port", "8000"]
