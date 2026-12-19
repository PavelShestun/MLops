# ДЗ 5: MLflow — трекинг экспериментов с PyTorch

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/track/torch/model` | PyTorch (CPU-индекс), `IrisMLP`, обучение мини-батчами, стадии DVC `train`/`evaluate` на нейросети, тесты модели |
| `pshestun/track/mlflow/server` | MLflow, сервер в фоне, три run с параметрами и историей `train_loss` |
| `pshestun/track/mlflow/artifacts` | артефакты: `loss.png`, матрица ошибок, модель; поиск лучшего run |
| `pshestun/track/mlflow/autolog` | Lightning (отдельная группа зависимостей) и `mlflow.pytorch.autolog()` |
| `pshestun/track/mlflow/report` | тесты экспериментов без сервера, этот отчёт |

## Модель

`IrisMLP`: 4 признака → 16 нейронов (ReLU) → 3 класса. Среднее и отклонение признаков
хранятся в модели как буферы, поэтому на вход подаются сырые сантиметры.
Обучение — Adam, мини-батчи через `make_batches` из ДЗ 4, accuracy через `metrics.accuracy`.

| Модель | accuracy на test (45 объектов) |
|---|---:|
| ближайший центроид (ДЗ 3) | 0.8889 |
| IrisMLP, `params.yaml → train` | 0.9556 |

Torch ставится из индекса `download.pytorch.org/whl/cpu` (`[tool.uv.sources]`): версия
`2.16.0+cpu` без CUDA в разы меньше.

## MLflow

Сервер:

```bash
nohup .venv/bin/mlflow server --backend-store-uri sqlite:///mlflow.db \
  --artifacts-destination ./mlartifacts --host 127.0.0.1 --port 5000 \
  </dev/null >mlflow.log 2>&1 &
mlflow_pid=$!
```

- **backend store** `mlflow.db` (SQLite) — эксперименты, параметры, метрики, теги;
  параметры хранятся строками, поэтому в фильтрах `params.hidden = '16'`;
- **artifact store** `mlartifacts/` — файлы run и модели.

| Модуль | Что делает |
|---|---|
| `experiments.runs` | 3 run: `log_params`, `log_metric("train_loss", step=epoch)`, `test_accuracy` |
| `experiments.artifacts` | то же + `log_artifact(loss.png)`, `log_figure(confusion_matrix.png)`, `mlflow.pytorch.log_model` |
| `experiments.search` | `mlflow.search_runs` с фильтром и сортировкой → лучший run |
| `experiments.autolog` | Lightning `Trainer` + `mlflow.pytorch.autolog()` |

### Результаты (эксперимент `iris`)

| run | test_accuracy |
|---|---:|
| lr=0.01, hidden=16 | 0.9556 |
| lr=0.1, hidden=32 | 0.9333 |
| lr=0.001, hidden=16 | 0.9556 |

Слишком большой шаг `lr=0.1` даёт худший результат. Два run делят первое место:
тест всего из 45 объектов, одна ошибка — это 2,2 % accuracy.

### Ручное логирование против autolog (эксперимент `iris-autolog`)

| run | epochs | val_accuracy |
|---|---:|---:|
| lr=0.01, hidden=16 | 30 | 0.9556 |
| lr=0.1, hidden=32 | 30 | 1.0000 |
| lr=0.001, hidden=16 | 60 | 0.9111 |

Ручной run пишет 5 выбранных параметров (`lr, epochs, hidden, batch_size, seed`).
Autolog сам записал 13: все настройки оптимизатора (`optimizer_name, lr, betas, eps,
weight_decay, amsgrad, …`) и `epochs`, метрики из `self.log` по эпохам и модель.
Зато размер скрытого слоя и батча он не знает — их пришлось бы логировать вручную.

Модель с артефактом pickle: при загрузке может выполниться произвольный код,
поэтому загружаем только свои модели. Модель из MLflow загружается так:
`mlflow.pytorch.load_model(model_uri)`.

## Тесты

`tests/test_experiments.py` проверяет эксперименты без сервера: tracking URI подменяется
через `monkeypatch` на SQLite во временной папке. Проверяется число run, параметры,
история `train_loss` по шагам, поиск лучшего run и графики.
Всего 39 тестов, покрытие 96% (`autolog.py` исключён: Lightning в отдельной группе).

## Остановка сервера

```bash
kill -TERM "$mlflow_pid" && wait "$mlflow_pid"
ss -ltn 'sport = :5000'   # порт больше не слушается
```
