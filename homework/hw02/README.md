# ДЗ 2: Git — ветки, коммиты и Pull Request

## Схема веток

Ветки именуются `автор/направление/вариация/подвариация`, например `pshestun/setup/lint/ruff`.
Все имена одной глубины (4 части): git хранит ветки как файлы в `.git/refs/heads/`,
поэтому ветка `pshestun/setup` не может существовать одновременно с `pshestun/setup/uv/init`.

`main` почти не меняется. Работа идёт цепочкой: каждая новая ветка создаётся от предыдущей,
а изменения вливаются через Pull Request в **родительскую** ветку, а не в `main`.

```
main
 └─ pshestun/setup/uv/init
     └─ pshestun/setup/lint/ruff
         └─ pshestun/setup/types/ty
             └─ pshestun/git/flow/base             ← ветка ДЗ 2
                 └─ pshestun/git/flow/class-index  ← фича, PR → base
```

## Что сделано

1. От ветки ДЗ 1 создана `pshestun/git/flow/base`, в ней — этот отчёт.
2. От неё создана фича-ветка `pshestun/git/flow/class-index`: функция `class_index()`
   (обратная к `class_name()`) и её использование в CLI — двумя отдельными коммитами.
3. Открыт Pull Request `class-index → base`, проверен diff и слит.
