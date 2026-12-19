"""Экспорт IrisMLP в ONNX и проверка паритета: ONNX Runtime должен отвечать так же, как PyTorch."""

from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from iris_mlops.model import N_FEATURES, IrisMLP

INPUT_NAME = "features"
OUTPUT_NAME = "logits"
OPSET = 18
# float32: порядок суммирования в ORT и PyTorch разный, расхождение ~1e-6 — норма
TOLERANCE = 1e-4


def export_onnx(model: IrisMLP, path: Path) -> None:
    """Сохранить граф модели в ONNX. Размер батча — динамический (ось 0)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    model.eval()
    example = torch.zeros(2, N_FEATURES)
    torch.onnx.export(
        model,
        (example,),
        str(path),
        input_names=[INPUT_NAME],
        output_names=[OUTPUT_NAME],
        dynamic_shapes={"x": {0: torch.export.Dim("batch")}},
        opset_version=OPSET,
        external_data=False,  # веса внутри .onnx, один файл
    )


def onnx_logits(path: Path, x: np.ndarray) -> np.ndarray:
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    (logits,) = session.run([OUTPUT_NAME], {INPUT_NAME: x.astype(np.float32)})
    return np.asarray(logits)


@dataclass(frozen=True)
class ParityReport:
    n: int
    max_abs_diff: float
    same_predictions: bool
    tolerance: float = TOLERANCE

    @property
    def passed(self) -> bool:
        return self.max_abs_diff <= self.tolerance and self.same_predictions

    def to_dict(self) -> dict[str, float | int | bool]:
        return {**asdict(self), "passed": self.passed}


def check_parity(model: IrisMLP, path: Path, x: torch.Tensor) -> ParityReport:
    """Сравнить логиты PyTorch и ONNX Runtime на одних и тех же входах."""
    with torch.no_grad():
        expected = model(x).numpy()
    actual = onnx_logits(path, x.numpy())
    return ParityReport(
        n=len(x),
        max_abs_diff=float(np.abs(expected - actual).max()),
        same_predictions=bool((expected.argmax(axis=1) == actual.argmax(axis=1)).all()),
    )
