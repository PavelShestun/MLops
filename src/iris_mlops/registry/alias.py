"""Направить алиас на версию: uv run python -m iris_mlops.registry.alias champion 2"""

import sys

from iris_mlops.registry import MODEL_NAME, client


def main(argv: list[str] | None = None) -> None:
    alias, version = (argv if argv is not None else sys.argv[1:])[:2]
    registry = client()
    registry.set_registered_model_alias(MODEL_NAME, alias, version)
    print("aliases:", registry.get_registered_model(MODEL_NAME).aliases)


if __name__ == "__main__":
    main()
