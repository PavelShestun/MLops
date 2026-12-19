# ДЗ 7: ONNX, проверка паритета и MLflow Model Registry

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/onnx/export/parity` | onnx/onnxscript/onnxruntime, стадия DVC `export`, тесты |
| `pshestun/debug/autograd/anomaly` | источник `NaN` в градиенте через `detect_anomaly` |
| `pshestun/registry/mlflow/versions` | две версии `iris-mlp` в реестре, стадии `Staging`/`Production` |
| `pshestun/registry/mlflow/alias` | алиас `champion`, загрузка по номеру, стадии и алиасу; тесты |
| `pshestun/registry/mlflow/report` | этот отчёт |

## 1. Экспорт в ONNX и паритет

Стадия `export` в `dvc.yaml`: `models/model.pt` → `models/model.onnx` + `parity.json`.

```bash
uv run dvc repro
uv run dvc dag   # … → train → export
```

- `torch.onnx.export` (экспортёр на `torch.export`), opset 18, вход `features` с динамическим
  батчем `[batch, 4]`, выход `logits` `[batch, 3]`, веса внутри файла (`external_data=False`).
- Стандартизация признаков встроена в `IrisMLP` как буферы, поэтому в графе ONNX она идёт
  первыми узлами `Sub` и `Div`, и сервису не нужно знать среднее и отклонение.
- Граф просмотрен в Netron (`uvx netron models/model.onnx`):
  `features → Sub → Div → Gemm → Relu → Gemm → logits`.

Проверка паритета — логиты PyTorch и ONNX Runtime на тех же 45 тестовых объектах:

```json
{
  "n": 45,
  "max_abs_diff": 3.814697265625e-06,
  "same_predictions": true,
  "tolerance": 0.0001,
  "passed": true
}
```

Расхождение ~4·10⁻⁶ — это погрешность float32 (порядок суммирования в ORT и PyTorch разный).
Если `passed` ложно, стадия завершается с ошибкой и пайплайн дальше не идёт.
Размер модели: `model.pt` 3.0 КБ, `model.onnx` 6.6 КБ (`hidden=4` после ДЗ 6).

Тесты (`tests/test_onnx_export.py`): паритет, батчи 1/7/100, проверка ловит изменённые
после экспорта веса, стадия на мини-проекте.

## 2. NaN в градиенте

`debug/06_anomaly.py`: `y = sqrt(x)`, третий элемент `x = 0` обнуляется маской.

| запуск | результат |
|---|---|
| без флагов | `loss = 3.0`, `x.grad = [0.25, 0.5, nan]` |
| `--anomaly` | `RuntimeError: Function 'SqrtBackward0' returned nan values in its 0th output.` |
| `--fix` (`sqrt(x + 1e-8)`) | `x.grad = [0.25, 0.5, 0.0]` |

Производная `sqrt` в нуле бесконечна, а `inf · 0 = nan`: маска в прямом проходе не спасает
обратный. `torch.autograd.set_detect_anomaly(True)` называет операцию, вернувшую `NaN`,
и показывает строку прямого прохода, где она создана. Режим замедляет обучение, поэтому
включается только за флагом.

## 3. Model Registry

Пакет `src/iris_mlops/registry/`, адрес сервера — штатная переменная `MLFLOW_TRACKING_URI`
(без неё скрипты сразу сообщают об ошибке, а не пишут в случайный локальный `mlflow.db`).

```bash
export MLFLOW_TRACKING_URI=http://127.0.0.1:5000
uv run python -m iris_mlops.registry.register --lr 0.001   # версия 1
uv run python -m iris_mlops.registry.register              # версия 2, params.yaml
```

| версия | lr | hidden | test_accuracy |
|---|---:|---:|---:|
| 1 | 0.001 | 4 | 0.8889 |
| 2 | 0.1 | 4 | 0.9778 |

У каждой версии — описание с параметрами и accuracy, у run — теги `git_commit`
и `train_data_md5` (связь с кодом и данными, как в ДЗ 6).

### Стадии (устаревший механизм)

```bash
uv run python -m iris_mlops.registry.stage 1 Staging
uv run python -m iris_mlops.registry.stage 2 Production
```

`version 1: Staging`, `version 2: Production` и `FutureWarning`: стадии устарели с MLflow 2.9.

### Алиас и загрузка по URI

Цветок для проверки — versicolor из тестовой выборки `[7.0, 3.2, 4.7, 1.4]`.

| URI | алиас | версия | вероятности (setosa, versicolor, virginica) | ответ |
|---|---|---:|---|---|
| `models:/iris-mlp/1` | — | 1 | 0.030, 0.306, 0.663 | virginica ✗ |
| `models:/iris-mlp/Staging` | — | 1 | 0.030, 0.306, 0.663 | virginica ✗ |
| `models:/iris-mlp@champion` | `champion → 1` | 1 | 0.030, 0.306, 0.663 | virginica ✗ |
| `models:/iris-mlp@champion` | `champion → 2` | 2 | 0.001, 0.998, 0.002 | versicolor ✓ |

Тот же URI после `alias champion 2` загрузил другую модель (другой run id).
Так выкатывают новую модель: код сервиса не меняется, переставляется указатель.
Откат — обратно `alias champion 1`. Обе версии остаются доступны по номерам.

`models:/iris-mlp@1` → `Registered model alias 1 not found`: после `@` идёт имя алиаса,
номер версии пишется через `/`.

Тесты (`tests/test_registry.py`) поднимают реестр на SQLite во временной папке.

## Что не повторялось

Конвертация MobileNetV2 из TensorFlow SavedModel через `tf2onnx`: требует TensorFlow
(~600 МБ) ради модели, не связанной с проектом. Экспорт, просмотр графа и проверка
ONNX выполнены на собственной модели.
