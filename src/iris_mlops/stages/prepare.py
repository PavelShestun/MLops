"""Стадия prepare: проверить сырые данные и превратить название сорта в номер класса."""

from pathlib import Path

from iris_mlops.dataset import FEATURES, TARGET, load_params, read_rows, write_rows
from iris_mlops.labels import class_index

RAW = Path("data/raw/iris.csv")
OUT = Path("data/prepared/iris.csv")


def main() -> None:
    params = load_params("prepare")
    rows = read_rows(RAW)

    prepared = []
    seen: set[tuple[str, ...]] = set()
    for row in rows:
        key = tuple(row[name] for name in (*FEATURES, "species"))
        if params["drop_duplicates"] and key in seen:
            continue
        seen.add(key)
        out = {name: row[name] for name in FEATURES}
        out[TARGET] = str(class_index(row["species"]))
        prepared.append(out)

    write_rows(OUT, prepared, [*FEATURES, TARGET])
    dedup = params["drop_duplicates"]
    print(f"prepare: {len(rows)} строк → {len(prepared)} (drop_duplicates={dedup})")


if __name__ == "__main__":
    main()
