# ДЗ 2: Git — ветки, коммиты и Pull Request

## Схема веток

Ветки именуются `автор/направление/вариация/подвариация`, например `pshestun/setup/lint/ruff`.
Все имена одной глубины (4 части): git хранит ветки как файлы в `.git/refs/heads/`,
поэтому ветка `pshestun/setup` не может существовать одновременно с `pshestun/setup/uv/init`.

`main` почти не меняется. Работа идёт цепочкой: каждая новая ветка создаётся от предыдущей,
а изменения вливаются через Pull Request в **родительскую** ветку, а не в `main`.
Так в diff каждого PR видны только его изменения.

```
main
 └─ pshestun/setup/uv/init
     └─ pshestun/setup/lint/ruff
         └─ pshestun/setup/types/ty
             └─ pshestun/git/flow/base                    ← ветка ДЗ 2, сюда вливаются PR
                 ├─ pshestun/git/flow/class-index         PR #1
                 ├─ pshestun/git/conflict/greeting-ru     PR #2
                 ├─ pshestun/git/conflict/greeting-version PR #3 (конфликт)
                 └─ pshestun/git/conflict/greeting-fix    PR #4 (исправление)
```

## Pull Requests

| PR | Ветка → `pshestun/git/flow/base` | Что делает |
|---|---|---|
| #1 | `git/flow/class-index` | функция `class_index()` и её вызов в CLI — 2 коммита |
| #2 | `git/conflict/greeting-ru` | приветствие CLI на русском |
| #3 | `git/conflict/greeting-version` | версия `v0.1` в той же строке → конфликт с #2 |
| #4 | `git/conflict/greeting-fix` | возвращает `v0.1`, потерянную при разрешении конфликта |

Все PR слиты с `--merge`: в истории остаётся merge-коммит `Merge pull request #N`.

## Конфликт слияния

PR #2 и PR #3 ответвились от одного коммита и изменили одну строку. После слияния #2
GitHub показал для #3 «This branch has conflicts that must be resolved».

Разрешение — локально, влив свежую `base` в фича-ветку:

```bash
git fetch
git merge origin/pshestun/git/flow/base   # CONFLICT в src/iris_mlops/__init__.py
# правка файла: убрать маркеры <<<<<<< ======= >>>>>>>
git add src/iris_mlops/__init__.py        # «конфликт разрешён»
git commit --no-edit && git push          # PR #3 стал зелёным
```

### Ошибка и вывод

При разрешении была принята только входящая версия (Accept Incoming), и `v0.1` из PR #3
**тихо потерялась**: git принял результат, PR слился, ошибок не было.
Исправлено отдельным PR #4.

Вывод: git проверяет только отсутствие маркеров конфликта, а не правильность результата.
После разрешения конфликта нужно смотреть `git diff --staged` и сверять работу кода
с ожиданием; надёжная защита — тесты в CI (ДЗ 4 и ДЗ 13).

## Полезные команды

| Команда | Зачем |
|---|---|
| `git switch -c <ветка>` | создать ветку от текущей и перейти в неё |
| `git add <файл>` / `git commit -am` | положить в индекс выбранное / все отслеживаемые изменения |
| `git push -u origin <ветка>` | отправить ветку и связать с удалённой |
| `gh pr create --base <родитель>` | открыть PR в родительскую ветку |
| `gh pr merge N --merge` | слить PR с merge-коммитом |
| `git fetch` / `git pull` | скачать изменения / скачать и влить в текущую ветку |
| `git log --oneline --graph` | граф истории |
