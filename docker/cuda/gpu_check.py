"""Что контейнер получил от образа, а что — от хоста.

CUDA runtime (libcudart) лежит в образе nvidia/cuda. CUDA driver (libcuda) — часть драйвера
видеокарты: он всегда приходит с хоста. Без него GPU недоступен, даже если runtime есть.
"""

import ctypes
import os
import platform

print("Архитектура контейнера:", platform.machine())

checks = [
    ("CUDA runtime (лежит в образе)", "libcudart.so.12"),
    ("CUDA driver (пробрасывается с хоста)", "libcuda.so.1"),
]
loaded = {}
for title, lib in checks:
    try:
        loaded[lib] = ctypes.CDLL(lib)
        print(f"[OK]   {title}: {lib}")
    except OSError:
        print(f"[NO]   {title}: {lib} не найден")

devices = [d for d in os.listdir("/dev") if d.startswith("nvidia") or d == "dxg"]
print("Устройства /dev/nvidia*, /dev/dxg:", devices or "нет")

# Драйвер загрузился — спросим у него сами видеокарты (CUDA Driver API)
cuda = loaded.get("libcuda.so.1")
if cuda is not None:
    status = cuda.cuInit(0)
    count = ctypes.c_int()
    if status == 0 and cuda.cuDeviceGetCount(ctypes.byref(count)) == 0:
        for i in range(count.value):
            name = ctypes.create_string_buffer(100)
            memory = ctypes.c_size_t()
            cuda.cuDeviceGetName(name, 100, i)
            cuda.cuDeviceTotalMem_v2(ctypes.byref(memory), i)
            print(f"[GPU {i}] {name.value.decode()}, {memory.value / 2**30:.1f} ГиБ")
    else:
        print(f"[NO]   cuInit вернул код {status}: драйвер есть, но устройства не видны")
