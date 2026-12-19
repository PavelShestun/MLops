#!/usr/bin/env bash
# Поднять локальное S3-хранилище RustFS в Docker (практика 3, часть 2).
#   9000 — S3 API (им пользуется DVC), 9001 — веб-консоль.
# Ключи берутся из .env, данные живут в именованном томе s3data.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  echo "Нет файла .env: cp .env.example .env и впишите свои ключи" >&2
  exit 1
fi
set -a; source .env; set +a

if docker container inspect s3 >/dev/null 2>&1; then
  echo "Контейнер s3 уже существует — запускаю его"
  docker start s3 >/dev/null
else
  docker volume create s3data >/dev/null
  # -e ИМЯ без значения передаёт переменную из текущего окружения
  docker run -d --name s3 \
    -p 127.0.0.1:9000:9000 \
    -p 127.0.0.1:9001:9001 \
    -v s3data:/data \
    -e RUSTFS_ACCESS_KEY \
    -e RUSTFS_SECRET_KEY \
    -e RUSTFS_CONSOLE_ENABLE=true \
    --restart=unless-stopped \
    docker.io/rustfs/rustfs:latest >/dev/null
fi

for _ in $(seq 1 30); do
  # -s без -S: молчим, пока сервер стартует и рвёт соединения
  if curl -fs -o /dev/null http://127.0.0.1:9000/health; then
    echo "RustFS работает: S3 API http://127.0.0.1:9000, консоль http://127.0.0.1:9001"
    exit 0
  fi
  sleep 1
done
echo "RustFS не ответил за 30 с, смотрите: docker logs --tail 50 s3" >&2
exit 1
