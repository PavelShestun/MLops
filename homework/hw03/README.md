# ДЗ 3: DVC — версионирование данных и пайплайн

## Идея

Git хранит код, DVC — данные и результаты. В git попадают только маленькие
файлы-указатели с хешами (`*.dvc`, `dvc.lock`), сами файлы лежат в кеше
`.dvc/cache` и в удалённом хранилище (remote).

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/data/dvc/init` | DVC в dev-зависимостях, `dvc init`, скрипт загрузки, `dvc add data/raw/iris.csv` |
| `pshestun/data/dvc/remote` | remote `storage` — локальная папка `~/dvc-storage/iris-mlops`, `dvc push`, проверка `dvc pull` в чистом клоне |
| `pshestun/data/dvc/pipeline` | `params.yaml`, четыре стадии, `dvc.yaml`, базовый прогон и эксперимент |
| `pshestun/data/lfs/compare` | опыт Git LFS против обычного Git (`lfs_lab.sh`) |
| `pshestun/data/dvc/rustfs` | своё S3-хранилище RustFS в Docker, бакет `iris-mlops`, remote `s3` по умолчанию |

## Часть 1: Git LFS против обычного Git

Скрипт `homework/hw03/lfs_lab.sh` во временном каталоге создаёт два репозитория
с одинаковыми «моделями» по 2 МиБ, удаляет их следующим коммитом и клонирует оба.

| Репозиторий | `HEAD~1:model.bin` в истории Git | Размер пакета клона |
|---|---:|---:|
| с Git LFS | 132 байта (указатель) | ~2 КиБ |
| обычный Git | 2 097 152 байта | ~4 МиБ |

Без LFS каждая версия большого файла навсегда остаётся в истории и скачивается
любым клоном, даже после удаления. LFS хранит в Git указатель (`oid sha256`, `size`),
а содержимое — на LFS-сервере хостинга. DVC решает ту же задачу, но хранилище
выбираем сами (папка, S3), и DVC умеет пайплайны и метрики — поэтому в проекте DVC.

## Часть 2: своё S3-хранилище RustFS

RustFS — S3-совместимый сервер, поднятый локально в Docker (`scripts/rustfs_up.sh`):
порт 9000 — S3 API для DVC, 9001 — веб-консоль, данные — в томе `s3data`.
Ключи доступа придумываются самостоятельно и лежат в `.env` (в `.gitignore`);
в репозитории только шаблон `.env.example`.

Бакет `iris-mlops` создаётся отдельно (консоль или `create_bucket`): DVC бакеты
не создаёт, первый `dvc push` без бакета упал с `NoSuchBucket`.

```bash
uv run dvc remote add s3 s3://iris-mlops/dvc
uv run dvc remote modify s3 endpointurl http://127.0.0.1:9000
uv run dvc remote modify --local s3 access_key_id ...       # → .dvc/config.local
uv run dvc remote modify --local s3 secret_access_key ...   #   (игнорируется git)
uv run dvc remote default s3
uv run dvc push                # 5 files pushed
uv run dvc status -c           # Cache and remote 's3' are in sync
```

В `.dvc/config` (в git) — только адрес и endpoint, ключи — в `.dvc/config.local`.
Для перехода в настоящее облако (AWS, Яндекс Облако) меняются только `url`,
`endpointurl` и ключи. Старый remote `storage` (папка) оставлен как запасной.

`dvc push` отправил 5 файлов — версии текущего коммита (сырые данные, prepared,
train, test, модель). Объекты старых экспериментов есть только в первом remote:
push по умолчанию отправляет то, на что ссылается рабочая копия.

## Данные

`scripts/download_iris.py` один раз скачивает Iris (150 строк, md5 `013d0da0…`).
Исходные данные — не стадия пайплайна: их нельзя пересоздать командой, поэтому
они версионируются через `dvc add`, а в git лежит `data/raw/iris.csv.dvc`.

Проверка воспроизводимости: в свежем `git clone` есть только `iris.csv.dvc`;
после `dvc pull` появляется `iris.csv` (151 строка с заголовком).

## Пайплайн

```
data/raw/iris.csv.dvc → prepare → split → train → evaluate
                                     └──── test.csv ───┘
```

| Стадия | Вход | Выход | Параметры |
|---|---|---|---|
| prepare | `data/raw/iris.csv` | `data/prepared/iris.csv` — без дубликатов, сорт → номер класса | `prepare.drop_duplicates` |
| split | prepared | `data/split/train.csv`, `test.csv` — стратифицированно | `split.test_ratio`, `split.seed` |
| train | train.csv | `models/centroids.json` — модель «ближайший центроид» | — |
| evaluate | модель + test.csv | `metrics.json` (метрика, хранится в git) | — |

`dvc.lock` хранит хеши всех входов, выходов и значения параметров. `dvc repro`
сравнивает их с текущими файлами и пересчитывает только устаревшие стадии;
повторный запуск без изменений — `Data and pipelines are up to date`.

## Эксперимент

| test_ratio | train | test | accuracy |
|---:|---:|---:|---:|
| 0.2 | 119 | 30 | 0.9 |
| 0.3 | 104 | 45 | 0.8889 |

После правки `split.test_ratio` команда `dvc status` показала изменение только у
стадии `split`; `prepare` была пропущена, `split → train → evaluate` пересчитаны.
Сравнение — `dvc params diff` и `dvc metrics diff`.

## Как воспроизвести

```bash
uv sync
uv run dvc pull      # данные и результаты из хранилища
uv run dvc repro     # пересчитать устаревшие стадии
uv run dvc dag       # граф
uv run dvc metrics show
```

Перед `dvc pull` из S3: запустить RustFS (`scripts/rustfs_up.sh`) и прописать ключи
через `dvc remote modify --local`. Без Docker можно взять запасной remote:
`uv run dvc pull -r storage`.
