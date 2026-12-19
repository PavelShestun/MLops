# ДЗ 12: ConfigMap, Secret и постоянный том — настройки, ключ API и обучение в кластере

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/k8s/config/configmap` | ConfigMap `iris-serve-config` с путём к модели, Deployment читает её через `envFrom` |
| `pshestun/k8s/config/secret` | ключ API в Secret, подключён файлом; `/predict` требует `X-API-Key` (образ 0.3) |
| `pshestun/k8s/storage/pvc` | Job обучения в кластере: данные из ConfigMap файлами, версия модели на PVC |
| `pshestun/k8s/storage/report` | этот отчёт |

## ConfigMap → переменные окружения

`k8s/configmap.yaml` — настройки отдельно от шаблона Pod, `envFrom` делает каждый ключ
переменной окружения.

| Шаг | `echo $MODEL_PATH` в Pod |
|---|---|
| `apply` ConfigMap с `/models/v1` и Deployment | `/models/v1` |
| ConfigMap изменена на `/models/v2`, `apply`, через 5 с | **`/models/v1`** — Pod не изменились |
| `kubectl rollout restart deployment/iris-serve` | `/models/v2`, ответ `"model_version":"v2"` |

Переменные окружения задаются один раз при старте процесса. Правка ConfigMap не трогает
работающие Pod — нужен перезапуск. `rollout restart` меняет аннотацию в шаблоне, и Deployment
заменяет реплики по одной, без простоя.

## Secret → файл

Ключ хранится в Secret `iris-serve-secret` и подключается томом: ключ `.api-key` становится
скрытым файлом `/etc/iris-secret/.api-key`. Путь к файлу задаёт ConfigMap (`API_KEY_FILE`).
Сервис сравнивает заголовок `X-API-Key` с содержимым файла через `hmac.compare_digest`
(время сравнения не зависит от того, сколько символов совпало). `/health` без ключа —
его вызывают пробы.

- Secret создаётся командой со случайным ключом и в Git не попадает:
  `kubectl create secret generic iris-serve-secret --from-literal=.api-key="$(openssl rand -hex 16)"`.
- **Deployment раньше Secret:** новый Pod завис в `ContainerCreating` с
  `FailedMount … secret "iris-serve-secret" not found`. Старые реплики продолжали работать.
  После создания Secret обновление завершилось само.
- Запрос без ключа → `401`, с ключом → `200`, `"model_version":"v2"`.
- `ls -la /etc/iris-secret`: `.api-key` — ссылка на `..data/.api-key`, а `..data` — ссылка на
  каталог с отметкой времени. При смене Secret kubelet пишет новый каталог и разом
  переключает `..data` — приложение не увидит наполовину записанный файл.
- **Base64 — не шифрование.** В `kubectl get secret -o yaml` значение `NzI0NWFk…`,
  `base64 -d` возвращает ключ открытым текстом. Secret защищают права доступа к API
  Kubernetes, а не кодировка.

### Смена ключа без перезапуска

Сервис читает файл на каждый запрос. После `kubectl apply` нового Secret старый ключ через
~60 с получил `401`, а Pod не перезапускались (`RESTARTS 0`, прежний возраст) — kubelet
обновил файл в работающих контейнерах. Это отличие тома от переменной окружения: `MODEL_PATH`
без перезапуска не менялся.

Новый ключ в этом прогоне проверить не удалось — ошибка в команде проверки:

```bash
NEW=$(openssl rand -hex 16) && kubectl … && sleep 60 && kubectl port-forward … &
```

`&` в конце отправляет в фон **всю** цепочку `&&`, включая присваивание. `NEW` получил
значение только в фоновом процессе, а в терминале остался пустым — поэтому и вторая
проверка, и запрос в ветке PVC с `X-API-Key: $NEW` получили `401`. В отдельной проверке
перед ДЗ новый ключ начал работать через 46 с после смены Secret, старый получил `401`
(тест `test_rotated_key_works_without_restart` проверяет то же без кластера).

## PVC и обучение в кластере

```bash
kind load docker-image iris-train:0.3 --name iris --nodes iris-worker,iris-worker2
kubectl apply -f k8s/pvc.yaml -n stage
kubectl create configmap iris-data -n stage --from-file=data/split/
kubectl apply -f k8s/train-job.yaml -n stage
```

- `StorageClass standard`: `rancher.io/local-path`, `WaitForFirstConsumer`, `reclaimPolicy Delete`.
  Заявка `iris-models` сначала `Pending` с событием
  `waiting for first consumer to be created before binding`.
- **ConfigMap как файлы:** `--from-file=data/split/` превратил `train.csv` и `test.csv` (2.8 КБ)
  в ключи ConfigMap, Job подключил их файлами в `/app/data/split`.
- Job `iris-train` (образ из ДЗ 10, `MODEL_VERSION=v3`) завершился `Completed`:

  ```text
  train: TrainConfig(lr=0.1, epochs=100, hidden=4, batch_size=16, seed=42), loss 0.677 → 0.049
  evaluate: {'accuracy': 0.9778, 'n_test': 45}
  publish: /artifacts/v3, accuracy 0.9778, ...
  ```

  Заявка стала `Bound`, том `pvc-cc9a24ae…` создан на `iris-worker2` — там, где запустился Job.
  Модель совпала с обученной в Docker (ДЗ 10): md5 `874ee170…`.
- Сервис переведён на PVC (`MODEL_PATH=/models/v3`). Раньше реплики стояли на обоих worker,
  после переключения **все три — на `iris-worker2`**: том `local-path` лежит на диске одного
  узла, и планировщик ставит Pod только туда.
- **Повтор Job** с той же версией: `Failed`, `publish: версия v3 уже есть в /artifacts`.
  `backoffLimit: 0` — повторять детерминированное обучение бессмысленно.
- **Данные переживают Pod:** удалены Deployment и Job, заявка и том остались `Bound`; новый
  Deployment увидел в `/models` каталог `v3`.
- `kubectl delete ns stage` удалил заявку, а с ней — по политике `Delete` — и сам том:
  `kubectl get pv` → `No resources found`.

## Что где хранится

| Что | Где | Почему |
|---|---|---|
| путь к модели, путь к ключу | ConfigMap `iris-serve-config` (в Git) | обычные настройки, меняются без правки Deployment |
| данные для обучения | ConfigMap `iris-data` из файлов | маленькие, только для чтения; источник — DVC |
| ключ API | Secret `iris-serve-secret` (не в Git) | значение секретное, создаётся командой |
| версии модели | PVC `iris-models` | должны пережить Pod, Job пишет — сервис читает |

## Проверки

`uv run pytest -q` — 71 тест.
