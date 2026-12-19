"""Профиль цикла обучения IrisMLP: 5 шагов, из них записываются 3 → loop.trace.json.

time.sleep в load_batch имитирует медленное чтение данных (диск, сеть).
"""

import time
from pathlib import Path

import torch
from torch import nn
from torch.profiler import ProfilerActivity, profile, record_function, schedule

from iris_mlops.model import IrisMLP
from iris_mlops.training import load_tensors
from iris_mlops.transforms import make_batches

torch.manual_seed(0)
x_all, y_all = load_tensors(Path("data/split/train.csv"))
batches = list(make_batches(list(range(len(x_all))), 16))

model = IrisMLP(x_all.mean(dim=0), x_all.std(dim=0), hidden=16)
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
loss_fn = nn.CrossEntropyLoss()


def load_batch(step: int) -> tuple[torch.Tensor, torch.Tensor]:
    time.sleep(0.02)
    batch = batches[step % len(batches)]
    return x_all[batch], y_all[batch]


def save_trace(prof: profile) -> None:
    prof.export_chrome_trace("loop.trace.json")
    print("saved loop.trace.json")


with profile(
    activities=[ProfilerActivity.CPU],
    schedule=schedule(wait=1, warmup=1, active=3),
    on_trace_ready=save_trace,
) as prof:
    for step in range(5):
        with record_function("load_batch"):
            x, y = load_batch(step)
        with record_function("forward"):
            loss = loss_fn(model(x), y)
        with record_function("backward"):
            optimizer.zero_grad()
            loss.backward()
        with record_function("optimizer_step"):
            optimizer.step()
        prof.step()

print(prof.key_averages().table(sort_by="cpu_time_total", row_limit=8))
