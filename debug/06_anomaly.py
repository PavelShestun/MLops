"""Поиск источника NaN в градиентах через torch.autograd.set_detect_anomaly.

uv run python debug/06_anomaly.py             # в x.grad появляется nan
uv run python debug/06_anomaly.py --anomaly   # RuntimeError указывает на SqrtBackward0
uv run python debug/06_anomaly.py --fix       # eps под корнем — градиент конечный
"""

import sys

import torch

if "--anomaly" in sys.argv:
    # включать до прямого прохода; замедляет работу, поэтому только за флагом
    torch.autograd.set_detect_anomaly(True)

eps = 1e-8 if "--fix" in sys.argv else 0.0
x = torch.tensor([4.0, 1.0, 0.0], requires_grad=True)
mask = torch.tensor([1.0, 1.0, 0.0])
y = torch.sqrt(x + eps)  # производная sqrt в нуле бесконечна
loss = (y * mask).sum()  # маска обнуляет третий элемент, но inf * 0 = nan
print("loss =", loss.item())
loss.backward()
print("x.grad =", x.grad)
