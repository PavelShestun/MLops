"""Перевести версию на стадию (устаревший механизм, оставлен для сравнения с алиасами).

uv run python -m iris_mlops.registry.stage 1 Staging
"""

import sys

from iris_mlops.registry import MODEL_NAME, client


def main(argv: list[str] | None = None) -> None:
    version, stage = (argv if argv is not None else sys.argv[1:])[:2]
    registry = client()
    registry.transition_model_version_stage(MODEL_NAME, version, stage)
    versions = registry.search_model_versions(f"name='{MODEL_NAME}'")
    for mv in sorted(versions, key=lambda mv: int(mv.version)):
        print(f"version {mv.version}: stage = {mv.current_stage}")


if __name__ == "__main__":
    main()
