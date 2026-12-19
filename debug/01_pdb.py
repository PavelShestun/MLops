"""Отладка формы тензора в pdb: бинарный классификатор «setosa или нет» на данных Iris.

uv run python debug/01_pdb.py                      # остановка в pdb на каждом шаге
PYTHONBREAKPOINT=0 uv run python debug/01_pdb.py   # без остановок
"""

from pathlib import Path

import torch
from torch import nn

from iris_mlops.training import load_tensors

torch.manual_seed(0)
x, labels = load_tensors(Path("data/split/train.csv"))
y = (labels == 0).float()  # 1.0 — setosa, 0.0 — остальные

model = nn.Sequential(nn.Linear(4, 8), nn.ReLU(), nn.Linear(8, 1))
optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
loss_fn = nn.BCEWithLogitsLoss()

for step in range(5):
    breakpoint()
    out = model(x)
    loss = loss_fn(out, y)
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
    print(f"step={step} loss={loss.item():.4f}")
