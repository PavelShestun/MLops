"""Профиль одного прямого и обратного прохода: широкая сеть против нашей IrisMLP."""

from pathlib import Path

import torch
from torch import nn
from torch.profiler import ProfilerActivity, profile

from iris_mlops.model import IrisMLP
from iris_mlops.training import load_tensors

x_iris, _ = load_tensors(Path("data/split/train.csv"))
cases = {
    "широкая сеть 512 → 2048 → 10, батч 256": (
        nn.Sequential(nn.Linear(512, 2048), nn.ReLU(), nn.Linear(2048, 10)),
        torch.rand(256, 512),
    ),
    f"IrisMLP 4 → 16 → 3, батч {len(x_iris)}": (
        IrisMLP(x_iris.mean(dim=0), x_iris.std(dim=0), hidden=16),
        x_iris,
    ),
}

for title, (model, x) in cases.items():
    with profile(activities=[ProfilerActivity.CPU]) as prof:
        out = model(x)
        out.sum().backward()
    print(f"== {title}")
    print(prof.key_averages().table(sort_by="cpu_time_total", row_limit=10))
