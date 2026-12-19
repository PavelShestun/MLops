# Проверка CUDA: runtime в образе против драйвера с хоста. Обучение Iris GPU не нужен.
# Сборка с контекстом docker/cuda:  docker build -t iris-cuda docker/cuda
FROM nvidia/cuda:12.9.1-runtime-ubuntu24.04

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/

# В образе CUDA нет Python — uv скачает его при сборке в /opt/python
ENV UV_PYTHON_INSTALL_DIR=/opt/python
RUN uv python install 3.12

WORKDIR /app
COPY gpu_check.py .
CMD ["uv", "run", "--python", "3.12", "gpu_check.py"]
