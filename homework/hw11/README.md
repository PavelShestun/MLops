# ДЗ 11: Kubernetes в kind — Pod, Deployment, Service, обновление и откат

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/k8s/kind/cluster` | кластер kind: control-plane + 2 worker, модель с хоста через `extraMounts` |
| `pshestun/k8s/pod/single` | одиночный Pod сервиса |
| `pshestun/k8s/deploy/replicas` | Deployment на 3 реплики с пробами и лимитами, Service |
| `pshestun/k8s/deploy/rollout` | неудачное обновление, обновление, откат, масштабирование, второй namespace |
| `pshestun/k8s/deploy/report` | этот отчёт |

## Кластер

```bash
kind create cluster --name iris --config k8s/kind-config.yaml   # из корня проекта
kind load docker-image iris-serve:0.1 iris-serve:0.2 --name iris
kubectl create namespace stage && kubectl create namespace production
```

```text
NAME                 STATUS   ROLES           VERSION   INTERNAL-IP   CONTAINER-RUNTIME
iris-control-plane   Ready    control-plane   v1.37.0   172.21.0.3    containerd://2.3.4
iris-worker          Ready    <none>          v1.37.0   172.21.0.2    containerd://2.3.4
iris-worker2         Ready    <none>          v1.37.0   172.21.0.4    containerd://2.3.4
```

- Каждый узел — контейнер Docker (`kindest/node:v1.37.0`). kind 0.33.0, kubectl 1.38.0
  (kubectl допускает отличие от API-сервера на одну минорную версию).
- Worker два, а не три, как на занятии: в WSL ~5 ГБ памяти.
- У узлов свой containerd, локальных образов Docker они не видят — `kind load docker-image`
  копирует образ в каждый узел.
- **Модель снаружи образа.** `extraMounts` подключает `./artifacts` хоста в узлы как
  `/artifacts`, Pod получает его через `hostPath` как `/models` (только чтение). Внутри
  узла видны `v1/` и `v2/` из ДЗ 10. Относительный путь kind считает от текущего каталога.

## Pod без контроллера

`k8s/pod.yaml`, `kubectl apply -f k8s/pod.yaml -n stage`:

- `ContainerCreating` → `1/1 Running` за секунду: образ уже в узле, скачивать нечего.
- `/health` изнутри контейнера и из отладочного BusyBox (`kubectl debug … --image=busybox`)
  по `localhost:8000` — у контейнеров одного Pod общая сеть, файловые системы разные.
- `kubectl delete pod/iris-serve` → `No resources found`: замену никто не создал.

## Deployment и Service

`k8s/deployment.yaml` + `k8s/service.yaml`:

```text
deployment.apps/iris-serve   3/3
replicaset.apps/iris-serve-69457485   3   3   3
service/iris-serve   ClusterIP   10.96.190.12   80/TCP

iris-serve-69457485-4x9f6   1/1   Running   10.244.2.3   iris-worker
iris-serve-69457485-kdsww   1/1   Running   10.244.2.4   iris-worker
iris-serve-69457485-rhn64   1/1   Running   10.244.1.2   iris-worker2
```

- Deployment → ReplicaSet → Pod. Имя Pod = имя ReplicaSet (`69457485` — хэш шаблона) +
  случайный суффикс. Планировщик раскидал реплики по обоим worker.
- **Пробы.** `HEALTHCHECK` из Dockerfile Kubernetes не использует. Readiness (`/health` раз
  в 5 с) решает, слать ли на Pod запросы; liveness (раз в 10 с) — перезапускать ли контейнер.
- **Ресурсы.** requests 50m CPU / 96 МиБ, limit 256 МиБ (сервис занимает ~62 МиБ) —
  `QoS Class: Burstable`. На занятии без них был `BestEffort`.
- **Самовосстановление.** После удаления `iris-serve-69457485-4x9f6` ReplicaSet сразу создал
  `…-vxbm2`: 2 с — `0/1 Running` (контейнер запущен, readiness ещё не прошла), 7 с — `1/1`.
- **Балансировка.** 9 запросов временного Pod `tester` на имя `iris-serve` разошлись по трём
  репликам: 5 / 2 / 2 (`kubectl logs -l app=iris-serve --prefix`). Все с адреса
  `10.244.1.3` — это IP Pod `tester`. Service выбирает реплику случайно, а не по кругу.
- С хоста: `kubectl port-forward svc/iris-serve -n stage 8080:80`. Service типа ClusterIP:
  NodePort с фиксированным портом из одного файла в двух namespace конфликтовал бы.

## Обновление и откат

| Шаг | Команда | Результат |
|---|---|---|
| ревизия 2 | `set image … serve=iris-serve:0.9` | новый Pod `ErrImagePull` → `ImagePullBackOff`: `pull access denied` — образа нет ни в узле, ни на Docker Hub. **Старые 3 реплики продолжают работать** |
| ревизия 3 | `set image … serve=iris-serve:0.2` | по одной замене; ответ `/predict` содержит `"model_version":"v1"` — работает образ 0.2 |
| ревизия 4 | `rollout undo --to-revision=1` | снова `iris-serve:0.1`; предупреждение о `last-applied-configuration` |
| — | `scale --replicas=5` | 5/5 без новой ревизии: шаблон Pod не менялся |

```text
NAME                    DESIRED   CURRENT   READY
iris-serve-6564859957   0         0         0      ← 0.9 (не запустился)
iris-serve-69457485     0         0         0      ← 0.1
iris-serve-6f76dbb5fd   3         3         3      ← 0.2
```

Неудачное обновление не уронило сервис: стратегия RollingUpdate (25% maxSurge,
25% maxUnavailable) добавляет новый Pod сверх трёх и убирает старый только после того,
как новый прошёл readiness. Новый так и не стал готов — старые остались.

Старые ReplicaSet хранятся с нулём реплик — по ним работает откат. `CHANGE-CAUSE` пустой:
причину изменения нужно записывать отдельно (аннотация `kubernetes.io/change-cause`).

## Один файл — два окружения

```text
NAMESPACE    NAME         READY   IMAGES
production   iris-serve   3/3     iris-serve:0.2
stage        iris-serve   5/5     iris-serve:0.1
```

- `kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml -n production` — те же имена
  в другом namespace не конфликтуют.
- `set image`, `undo` и `scale` меняют кластер, но не файл: stage после ручных команд
  разошёлся с `deployment.yaml`. Выбранная версия зафиксирована в файле
  (`image: iris-serve:0.2`) и применена к production через `apply` — файл в Git остаётся
  источником правды.

## Уборка

`kubectl delete ns stage production` удаляет всё внутри namespace. Кластер `iris` остаётся
для ДЗ 12; удалить его целиком — `kind delete cluster --name iris`.
