# ДЗ 14: Helm — один чарт для сервиса и обучения, окружения через файлы значений

Манифесты из ДЗ 11–12 (`k8s/`) превращены в чарт `helm/iris`: шаблоны + `values.yaml`.
Stage и production отличаются файлом значений, а не копиями YAML.

## Ветки

| Ветка | Чарт | Что сделано |
|---|---|---|
| `pshestun/helm/chart/serve` | 0.1.0 | сервис: ConfigMap (с хэшем в шаблоне Pod), Deployment, Service, NOTES; ключ API из готового Secret; `values-stage.yaml` |
| `pshestun/helm/chart/train` | 0.2.0 | PVC, Job обучения на каждую версию модели, данные через `--set-file`, init-контейнер `wait-model`; `values-production.yaml` |
| `pshestun/helm/chart/test` | 0.3.0 | HPA по выбору, `helm test` — проверка версии модели и `/predict` изнутри кластера |
| `pshestun/helm/chart/report` | — | этот отчёт |

`version` в `Chart.yaml` — версия шаблонов (0.1.0 → 0.3.0), `appVersion: "0.3"` — тег
образа `iris-serve`, если `image.tag` пуст. В `helm history` видны обе колонки.

## Устройство чарта

```text
helm/iris/
├── Chart.yaml               метаданные, version и appVersion
├── values.yaml              значения по умолчанию: v1, 3 реплики, без ключа, каталог узла
├── values-stage.yaml        v2, 2 реплики, ключ API
├── values-production.yaml   v3, PVC, обучение в кластере, ключ API
└── templates/
    ├── _helpers.tpl         имя ресурсов, метки, образ
    ├── configmap.yaml       MODEL_PATH, API_KEY_FILE
    ├── deployment.yaml      + checksum/config, init-контейнер, том Secret, PVC или hostPath
    ├── service.yaml
    ├── pvc.yaml             если models.persistence
    ├── train-data.yaml      ConfigMap с train.csv/test.csv из --set-file
    ├── train-job.yaml       Job iris-train-<версия>
    ├── hpa.yaml             если autoscaling.enabled
    ├── NOTES.txt            подсказки после установки
    └── tests/test-predict.yaml
```

Значения перекрываются по порядку: `values.yaml` → `-f файл` → `--set` / `--set-file`.
Secret с ключом чарт не создаёт: в values только имя Secret (`apiKey.existingSecret`).

## Рендер без кластера

| Команда | Результат |
|---|---|
| `helm lint helm/iris` | `1 chart(s) linted, 0 chart(s) failed` (`icon is recommended` — информация) |
| `helm template iris helm/iris` | ConfigMap, Service, Deployment; `replicas: 3`, `MODEL_PATH: /models/v1` |
| `--set replicaCount=5` | `replicas: 5` |
| `-f values-stage.yaml` | `replicas: 2`, `/models/v2`, `API_KEY_FILE` |
| снова без флагов | `replicas: 3` — `--set` действует только в одном вызове |
| `--set model.version=v1` / `v2` | разные `checksum/config`: `f2efb1a2…` и `6b6829b4…` |
| `--set train.enabled=true` | `fail`: `train.enabled=true требует models.persistence=true` |
| `-f values-production.yaml` без данных | `required`: `нужны данные: --set-file train.data.train=…` |
| `--set autoscaling.enabled=true` | появляется HorizontalPodAutoscaler, у Deployment пропадает `replicas` |

## Релиз в stage: ревизии и откат

| Ревизия | Команда | Результат |
|---|---|---|
| 1 | `helm upgrade --install iris helm/iris -n stage --create-namespace` | 3/3, ответ `"model_version":"v1"`, md5 `874ee170…`, без ключа |
| 2 | `helm upgrade … --set replicaCount=5` | 5/5; Secret'ы `sh.helm.release.v1.iris.v1`, `.v2` |
| 3 | `helm rollback iris 1` | 3/3, `Rollback to 1` — откат записан новой ревизией |
| 4 | `helm upgrade … -f values-stage.yaml` | 2 реплики, v2, без ключа `401`, с ключом `200` |
| 5 | `… --set image.tag=0.9 --rollback-on-failure --timeout 60s` | `failed`: `Deployment … not ready … context deadline exceeded` |
| 6 | (автоматически) | `Rollback to 4`: снова 2 Pod на v2, сервис всё время отвечал |
| 7 | обновление до чарта 0.3.0 | `helm test` → `Succeeded` |
| 8 | `--set autoscaling.enabled=true` | HPA `cpu: <unknown>/80%`, Deployment 1/1 |
| 9 | снова без HPA | HPA удалён, 2/2 |

- **ConfigMap и перезапуск.** В ДЗ 12 после правки ConfigMap Pod приходилось перезапускать
  вручную. Здесь в шаблоне Pod аннотация `checksum/config` — хэш отрендеренного ConfigMap.
  Ревизия 4 сменила `MODEL_PATH` → хэш → шаблон Pod, и Deployment сам заменил реплики.
- **Значения не наследуются.** `helm upgrade` по умолчанию не берёт значения прошлой
  ревизии: без `-f values-stage.yaml` релиз вернулся бы к v1 без ключа. Что задано
  пользователем — `helm get values iris -n stage`.
- **`--rollback-on-failure`** (в Helm 4 вместо `--atomic`) включает ожидание готовности
  и при неудаче откатывает релиз. Неверный тег `0.9` дал `ErrImagePull` у одного нового Pod,
  через 60 с Helm записал ревизию 5 как `failed` и сам вернул ревизию 4.
- `helm get manifest iris -n stage` — ровно три объекта: ConfigMap, Service, Deployment.
  Шаблоны с выключенным условием (PVC, Job, HPA) ничего не создают.

## Production: PVC и обучение в кластере

```bash
helm upgrade --install iris helm/iris -n production -f helm/iris/values-production.yaml \
  --set-file train.data.train=data/split/train.csv --set-file train.data.test=data/split/test.csv
```

- Через 8 с: Job `iris-train-v3` — `Running`, Pod сервиса — `Init:0/1`, заявка уже `Bound`
  (её запросил Pod Job). Init-контейнер `wait-model` пишет `ждём /models/v3/model.onnx`.
- Job: `accuracy 0.9778`, `publish: /artifacts/v3`. Сразу после этого init-контейнеры
  завершились, и сервис стартовал без перезапусков.
- Все Pod на `iris-worker` — там создан том `local-path`.
- `/health`: `v3 874ee170e118864ca8aef3d80508134b api-key` — та же модель, что в Docker (ДЗ 10)
  и в Job из ДЗ 12. Данные пришли через `--set-file` без изменений.
- **Job на каждую версию.** Spec Job менять нельзя, поэтому имя содержит версию:
  `iris-train-v3`. При обновлении до чарта 0.3.0 Job не изменился и не перезапускался;
  смена `model.version` создала бы новый Job, а Helm удалил бы старый.
- `helm list -A`: два релиза с одним именем `iris` в разных namespace — `stage` (ревизия 6,
  чарт 0.1.0) и `production` (ревизия 1, чарт 0.2.0).

## helm test

Pod с аннотацией `"helm.sh/hook": test` создаётся только по `helm test`. Он обращается к
сервису по имени Service (`http://iris-serve:80`), берёт ключ из того же Secret и
проверяет, что версия модели совпадает с `model.version`, а ответ `/predict` — `virginica`.

```text
helm test iris -n stage       Phase: Succeeded   health: ok версия v2 auth api-key   predict: virginica v2
helm test iris -n production  Phase: Succeeded   health: ok версия v3 auth api-key   predict: virginica v3
```

## HPA

С `autoscaling.enabled=true` поле `replicas` из Deployment пропадает, число реплик ведёт HPA.

- `cpu: <unknown>/80%`, `ScalingActive False FailedGetResourceMetric … pods.metrics.k8s.io`:
  в kind нет metrics-server, проценты CPU считать не из чего.
- Deployment сразу стал **1/1**, хотя HPA без метрик ничего не масштабирует. Helm 4
  применяет манифесты через server-side apply: поле `replicas`, которым владел Helm, удалено
  из манифеста — и Kubernetes вернул значение по умолчанию, 1.
- Ревизия 9 без HPA: HPA удалён, снова `replicas: 2`.

## Уборка

`helm uninstall` удалил всё, что создал релиз, включая PVC — а с ним по `reclaimPolicy Delete`
и том с моделью: `kubectl get pv` → `No resources found`. Secret'ы с ключом создавались
командой и ушли вместе с namespace. Кластер `iris` оставлен.

## Проверки

`helm lint` — без ошибок для всех трёх версий чарта; `uv run pytest -q` — 71 тест; CI на `pshestun/helm/chart/serve` — success.
