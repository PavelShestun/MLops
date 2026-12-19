# ДЗ 13: CI на GitHub Actions — проверки, тесты и сборка образов на каждый push

Практика показана на GitLab CI; здесь то же самое на GitHub Actions — репозиторий на GitHub.
Конфигурация — `.github/workflows/ci.yml`.

## Ветки

| Ветка | Что сделано |
|---|---|
| `pshestun/ci/lint/workflow` | задание `lint`: `uv sync --locked`, ruff check, ruff format --check, ty |
| `pshestun/ci/test/matrix` | задание `test`: pytest на Python 3.12 и 3.13, JUnit, покрытие, порог 90%, отчёты |
| `pshestun/ci/docker/build` | задание `docker`: образы serve и train с тегом коммита, проверка образа сервиса |
| `pshestun/ci/docker/report` | этот отчёт |

Ветка `pshestun/ci/lint/broken` была временной (опыт с ошибкой) и удалена.

## Что из практики и как это сделано на GitHub

| GitLab CI | GitHub Actions |
|---|---|
| `.gitlab-ci.yml`, раннер с тегами | `.github/workflows/ci.yml`, `runs-on: ubuntu-latest` — чистая машина GitHub на каждое задание |
| `stages: [test, build]` | `needs: lint`, `needs: test`: следующее задание ждёт успеха предыдущего |
| `rules: if $CI_COMMIT_BRANCH == …` | `on: push: branches: ["main", "pshestun/**"]` и `pull_request` |
| `parallel: matrix` | `strategy: matrix: python: ["3.12", "3.13"]`, `fail-fast: false` |
| `artifacts: reports: junit`, `expire_in` | `actions/upload-artifact`: `report.xml`, `coverage.xml`, `retention-days: 7` |
| поле `coverage:` с регулярным выражением | `coverage report --format=markdown` в сводку прогона, порог `--cov-fail-under=90` |
| `docker:dind`, `-t …:$CI_COMMIT_SHORT_SHA` | Docker уже есть на машине, `-t iris-serve:${GITHUB_SHA::7}` |
| `docker push` закомментирован | публикации нет, `permissions: contents: read` |

Дополнительно:

- `uv sync --locked` — CI падает, если `uv.lock` устарел относительно `pyproject.toml`;
- `enable-cache` в setup-uv — скачанные пакеты (torch и другие) переиспользуются между прогонами;
- `concurrency` с `cancel-in-progress` — новый push отменяет ещё идущий прогон того же ref;
- `ruff check --output-format=github` — ошибки становятся пометками на строках кода;
- в образе сервиса проверяется, что импорт `iris_mlops.serve` работает, а `torch` **нет**.

## Первый прогон упал ещё до проверок

```text
X Set up job
X Unable to resolve action `astral-sh/setup-uv@v10`, unable to find version `v10`
```

`uses: owner/repo@ref` берёт код action по тегу, ветке или хэшу коммита. У
`actions/checkout` и `actions/upload-artifact` есть «плавающий» тег `v7`, у
`astral-sh/setup-uv` после `v7` выпускаются только точные теги (`v10.4.2`). Исправлено
ссылкой на коммит, как советует сам setup-uv:

```yaml
uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
```

Тег автор может перевесить на другой код, и он выполнится в CI; хэш коммита — нет.
Во всех трёх ветках — отдельный коммит с этой правкой.

## Опыт: CI ловит ошибку

Во временной ветке в конец `publish.py` добавлен неиспользуемый `import string`:

```text
X Run uv run ruff check --output-format=github .
- Run uv run ruff format --check .
- Run uv run ty check src tests
X src/iris_mlops/publish.py:65:8: F401 `string` imported but unused
X src/iris_mlops/publish.py:65:1: E402 Module level import not at top of file
код выхода: 1
```

Первый упавший шаг останавливает задание, остальные пропущены (`-`). Ошибки показаны
пометками на строке 65 прямо в интерфейсе GitHub.

## Тесты и покрытие

```text
✓ ruff + ty in 19s
✓ pytest (Python 3.12) in 1m2s     TOTAL 581 15 97%   71 passed
✓ pytest (Python 3.13) in 47s      TOTAL 581 15 97%   71 passed
```

- Два задания матрицы шли параллельно; тесты на 3.13 проходят без изменений кода.
- `gh run download` скачал `test-reports-py3.12/` и `test-reports-py3.13/` с `report.xml` и
  `coverage.xml`; в JUnit: `tests="71" failures="0" errors="0"`.
- Тесты не требуют данных DVC и модели — машина CI получает только Git.
- **Порог покрытия:** локально `--cov-fail-under=99` при 97.42% — все 71 тест прошли, но
  `FAIL Required test coverage of 99% not reached`, код выхода 1. В CI порог 90%.
- Ошибка в моей первой команде: в `pytest … | tail -3; echo $?` `$?` — код выхода `tail`,
  поэтому показывался 0. Без конвейера (`> /tmp/cov.log; echo $?`) виден настоящий код 1.

## Сборка образов

```text
✓ ruff + ty in 18s
✓ pytest (Python 3.12) in 1m5s
✓ pytest (Python 3.13) in 48s
✓ образ serve in 23s     #17 naming to docker.io/library/iris-serve:d97946f
                         serve: импорт без ошибок
                         serve: torch в образе нет
✓ образ train in 1m59s   #17 naming to docker.io/library/iris-train:d97946f
d97946f (HEAD -> pshestun/ci/docker/build) CI: setup-uv по хэшу коммита …
```

- Тег образа совпадает с коротким хэшем коммита — по образу видно, из какого кода он собран.
- Образы serve и train собирались параллельно и только после обоих заданий тестов. Весь
  прогон занял около 3,5 минуты.
- На машине GitHub Docker собирает через BuildKit — вместо `Successfully tagged` в журнале
  `naming to`.
- Сборка из чистой копии репозитория локально дала тот же ID образа serve, что и
  `iris-serve:0.3` из ДЗ 12: в контекст сборки попадают только файлы из Git.

## Проверки

`uv run pytest -q` — 71 тест; `actionlint` — без замечаний.
