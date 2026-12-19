#!/usr/bin/env bash
# Практика 3, часть 1: что скачивает клон — обычный Git против Git LFS.
#
# В двух учебных репозиториях создаём одинаковые «модели» по 2 МиБ,
# коммитим, затем удаляем их следующим коммитом и сравниваем свежие клоны.
# Всё происходит во временном каталоге, наш проект не затрагивается.
set -euo pipefail

lab=$(mktemp -d "${TMPDIR:-/tmp}/lfs-lab.XXXXXX")
echo "Учебная площадка: $lab"
cd "$lab"

git init -q -b main lfs-demo
git init -q -b main no-lfs

# --- Репозиторий с LFS: *.bin уходят в LFS, в Git остаётся указатель
cd "$lab/lfs-demo"
git lfs install --local >/dev/null
git lfs track "*.bin" >/dev/null
dd if=/dev/urandom of=model.bin bs=1M count=2 status=none
dd if=/dev/urandom of=model-1.bin bs=1M count=2 status=none
git add .gitattributes model.bin model-1.bin
git commit -qm "Add models (LFS)"
echo
echo "== .gitattributes:"
cat .gitattributes
echo "== Что Git хранит вместо model.bin (указатель LFS):"
git cat-file -p HEAD:model.bin
echo "== git lfs ls-files:"
git lfs ls-files

# --- Обычный репозиторий: те же байты прямо в Git
cp model.bin model-1.bin "$lab/no-lfs/"
cd "$lab/no-lfs"
git add model.bin model-1.bin
git commit -qm "Add models (plain Git)"

# --- Удаляем модели и клонируем оба репозитория
cd "$lab"
for repo in lfs-demo no-lfs; do
  git -C "$repo" rm -q -- model.bin model-1.bin
  git -C "$repo" commit -qm "Remove models"
  # file:// — настоящая упаковка объектов, без жёстких ссылок локального клона
  GIT_LFS_SKIP_SMUDGE=1 git clone -q "file://$lab/$repo" "clone-$repo"
done

echo
printf '%-10s | %-28s | %s\n' "Репозиторий" "Размер HEAD~1:model.bin, байт" "Размер пакета клона (size-pack)"
for repo in lfs-demo no-lfs; do
  obj=$(git -C "clone-$repo" cat-file -s HEAD~1:model.bin)
  pack=$(git -C "clone-$repo" count-objects -vH | awk '/size-pack/ {print $2, $3}')
  printf '%-11s | %-29s | %s\n' "$repo" "$obj" "$pack"
done
echo
echo "Вывод: без LFS каждая старая версия модели навсегда в истории Git и"
echo "скачивается любым клоном. С LFS в истории только указатели ~130 байт,"
echo "а сами файлы лежат в LFS-хранилище и скачиваются по требованию."
echo
echo "Удалить площадку: rm -rf $lab"
