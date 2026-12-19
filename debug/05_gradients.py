"""Нормы градиентов по слоям глубокой сети: sigmoid против relu.

uv run python debug/05_gradients.py sigmoid
uv run python debug/05_gradients.py relu
"""

import sys

import torch
from torch import nn

activation = sys.argv[1] if len(sys.argv) > 1 else "sigmoid"
act = nn.Sigmoid if activation == "sigmoid" else nn.ReLU

torch.manual_seed(0)
layers: list[nn.Module] = []
for _ in range(10):
    layers += [nn.Linear(32, 32), act()]
model = nn.Sequential(*layers, nn.Linear(32, 1))

x = torch.rand(64, 32)
loss = model(x).pow(2).mean()
loss.backward()

for name, p in model.named_parameters():
    if name.endswith("weight") and p.grad is not None:
        print(f"{name:12s} grad norm = {p.grad.norm():.2e}")

total = torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
print(f"total grad norm before clipping = {total:.2e}")
