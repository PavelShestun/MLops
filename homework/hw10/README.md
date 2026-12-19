# ДЗ 10: Docker в ML — CUDA, версии модели, выбор версии в сервисе

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/dockerml/cuda/check` | образ `nvidia/cuda` и проверка: runtime в образе, драйвер с хоста |
| `pshestun/dockerml/model/versions` | выпуск версии: `$MODEL_DIR/$MODEL_VERSION/` с `model.onnx` и `metadata.json` |
| `pshestun/dockerml/serve/version` | сервис показывает версию, `MODEL_PATH` может быть каталогом версии |
| `pshestun/dockerml/serve/report` | этот отчёт |

## 1. CUDA: что в образе, а что с хоста

`docker/cuda/Dockerfile` — `nvidia/cuda:12.9.1-runtime-ubuntu24.04` + Python 3.12 через uv,
`docker/cuda/gpu_check.py` загружает две библиотеки и спрашивает драйвер о видеокартах.

```bash
docker build -t iris-cuda docker/cuda
```

| Запуск | `libcudart.so.12` (runtime) | `libcuda.so.1` (driver) | Результат |
|---|---|---|---|
| `docker run --rm iris-cuda` | `[OK]` | `[NO]` | `WARNING: The NVIDIA Driver was not detected` |
| `--gpus all` | — | — | `could not select device driver "" with capabilities: [[gpu]]` |
| `--device /dev/dxg -v /usr/lib/wsl:/usr/lib/wsl:ro -e LD_LIBRARY_PATH=/usr/lib/wsl/lib` | `[OK]` | `[OK]` | `[GPU 0] NVIDIA GeForce RTX 3060 Laptop GPU, 6.0 ГиБ` |

- **Runtime** (`libcudart`) — часть образа: он есть в контейнере всегда, даже без видеокарты.
- **Driver** (`libcuda`) — часть драйвера видеокарты, он живёт на хосте и в образ не входит.
  Без него GPU недоступен.
- `--gpus all` просит Docker подключить GPU через NVIDIA Container Toolkit. Он не установлен,
  поэтому Docker отказывает ещё до старта контейнера.
- В WSL видеокарта доступна через устройство `/dev/dxg`, а драйвер лежит в `/usr/lib/wsl/lib`.
  Если пробросить их вручную, `cuInit` проходит и драйвер видит RTX 3060 — без Toolkit.
- `env` показывает `CUDA_VERSION=12.9.1` (совпадает с тегом в `FROM`) и
  `NVIDIA_VISIBLE_DEVICES=all`: переменная лишь просит доступ, сама GPU не даёт.
- Образ весит ~4 ГБ. Для Iris GPU не нужен — CUDA-образ в обучении и сервисе не используется.

## 2. Версии модели

После стадий train → evaluate → export образ обучения запускает `python -m iris_mlops.publish`:

```
artifacts/
├── v1/  model.onnx  metadata.json
└── v2/  model.onnx  metadata.json
```

- `MODEL_DIR` — корень хранилища версий (в образе `/artifacts`), `MODEL_VERSION` — имя версии.
- Без `MODEL_VERSION` версия не выпускается: образ только обучает модель, как в ДЗ 8–9.
  Это важно для Compose: повторный `docker compose up` перезапускает тот же контейнер train,
  и выпуск версии в нём упал бы.
- Версия неизменяема: повторный выпуск v1 даёт
  `publish: версия v1 уже есть в /artifacts — нужна новая MODEL_VERSION`.
- Параметр обучения переопределяется без пересборки образа: `-e TRAIN_HIDDEN=16`
  (тип берётся из `params.yaml`). DVC такие запуски не видит, поэтому фактические параметры
  записываются в `metadata.json`.

```bash
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/data/split:/app/data/split:ro" -v "$PWD/artifacts:/artifacts" \
  -e MODEL_VERSION=v2 -e TRAIN_HIDDEN=16 -e GIT_COMMIT=$(git rev-parse --short HEAD) \
  iris-train:0.3
```

| Версия | hidden | loss (первая → последняя эпоха) | accuracy на тесте | ONNX | md5 |
|---|---:|---|---:|---:|---|
| v1 | 4 | 0.677 → 0.049 | **0.9778** | 6576 байт | `874ee170…` |
| v2 | 16 | 0.468 → **0.015** | 0.9556 | 6964 байт | `3f525902…` |

v2 лучше подстроилась под обучающую выборку (loss в три раза ниже), но на тесте ошиблась
чаще — переобучение. По одному loss выбирать модель нельзя; `metadata.json` хранит
accuracy, чтобы сравнить версии до выкладки.

`metadata.json` версии v2:

```json
{
  "version": "v2",
  "accuracy": 0.9556,
  "n_test": 45,
  "params": {"lr": 0.1, "epochs": 100, "hidden": 16, "batch_size": 16, "seed": 42},
  "onnx_md5": "3f525902d8f027dda06471ffd17b8a94",
  "git_commit": "616402e",
  "trained_at": "2026-12-19T21:05:41+00:00"
}
```

### Владелец файлов: `--user`

Процесс в контейнере по умолчанию работает от root, и файлы на хосте получают владельца root —
обычный пользователь не может их удалить (`Permission denied`), только `sudo` или контейнер:
`docker run --rm -v "$PWD/artifacts:/a" python:3.12-slim rm -rf /a/<версия>`.

С `--user "$(id -u):$(id -g)"` процесс работает от вашего uid, и `ls -l artifacts` показывает
`shestun shestun`. Чтобы образ работал от любого uid, каталоги `/app`, `/app/models` и
`/artifacts` открыты на запись, а `HOME=/tmp`.

## 3. Сервис выбирает версию

`MODEL_PATH` теперь может указывать на каталог версии. `/health` отдаёт `metadata.json`,
`/predict` — поле `model_version`. Без `metadata.json` (модель из DVC) `model_version` — `null`.

| Запуск `iris-serve:0.2` | `/predict [6.7, 3.0, 5.2, 2.3]` |
|---|---|
| `-v "$PWD/artifacts:/models:ro" -e MODEL_PATH=/models/v1` | `virginica` 0.9991, `model_version: v1`, md5 `874ee170…` |
| `-v "$PWD/artifacts:/models:ro" --env-file docker/serve.env` | `virginica` 1.0, `model_version: v2`, md5 `3f525902…` |

`docker/serve.env` — файл настроек для `--env-file` (`MODEL_PATH=/models/v2`). Один образ,
два контейнера — две версии модели. Переменная читается при старте: чтобы сменить версию,
контейнер пересоздают.

### Модель в образе или снаружи

| Вариант | Версия видна | Чтобы обновить модель |
|---|---|---|
| В образе (тег `iris-api:1.1-v1`) | по тегу образа | собрать и выпустить новый образ |
| Снаружи, через монтирование (сделано здесь) | `/health` → `metadata` | подключить другой каталог и пересоздать контейнер |

## Проверки

`uv run pytest -q` — 67 тестов, покрытие 97% (`publish.py` — 100%).
