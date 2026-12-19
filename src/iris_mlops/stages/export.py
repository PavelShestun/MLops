"""Стадия export: models/model.pt → models/model.onnx + проверка паритета → parity.json.

Если ONNX расходится с PyTorch больше допуска, стадия падает и пайплайн останавливается.
"""

import json
from pathlib import Path

from iris_mlops.model import load_model
from iris_mlops.onnx_export import check_parity, export_onnx
from iris_mlops.training import load_tensors

MODEL = Path("models/model.pt")
ONNX = Path("models/model.onnx")
TEST = Path("data/split/test.csv")
REPORT = Path("parity.json")


def main() -> None:
    model = load_model(MODEL)
    export_onnx(model, ONNX)
    x, _ = load_tensors(TEST)
    report = check_parity(model, ONNX, x)
    REPORT.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
    print(f"export: {ONNX} ({ONNX.stat().st_size} байт), parity {report.to_dict()}")
    if not report.passed:
        raise SystemExit("ONNX расходится с PyTorch — модель не готова к выкладке")


if __name__ == "__main__":
    main()
