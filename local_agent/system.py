"""Hardware status (GPU via nvidia-smi, RAM via the OS) and model recommendations."""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import time

_cache: dict[str, tuple[float, dict | None]] = {}


def gpu_status() -> dict | None:
    cached = _cache.get("gpu")
    if cached and time.time() - cached[0] < 3:
        return cached[1]
    info = None
    if shutil.which("nvidia-smi"):
        try:
            output = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout.strip().splitlines()[0]
            name, total, used, util, temp = [part.strip() for part in output.split(",")]
            info = {
                "name": name,
                "vram_total_mb": int(float(total)),
                "vram_used_mb": int(float(used)),
                "utilization": int(float(util)) if util.replace(".", "").isdigit() else None,
                "temperature": int(float(temp)) if temp.replace(".", "").isdigit() else None,
            }
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            info = None
    _cache["gpu"] = (time.time(), info)
    return info


def ram_status() -> dict | None:
    if os.name != "nt":
        try:
            pages, page_size = os.sysconf("SC_PHYS_PAGES"), os.sysconf("SC_PAGE_SIZE")
            available = os.sysconf("SC_AVPHYS_PAGES")
            return {"total_mb": pages * page_size // 2**20, "used_mb": (pages - available) * page_size // 2**20}
        except (ValueError, OSError, AttributeError):
            return None

    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return {
        "total_mb": status.ullTotalPhys // 2**20,
        "used_mb": (status.ullTotalPhys - status.ullAvailPhys) // 2**20,
    }


def recommend_models(vram_mb: int | None) -> dict:
    """Pick sensible defaults for the available VRAM (Q4_K_M sizes measured with Ollama)."""
    if vram_mb is None:
        return {"smart": "qwen3.5:4b", "fast": "qwen3.5:2b", "note": "No NVIDIA GPU detected: small models run best on CPU."}
    if vram_mb >= 15000:
        return {"smart": "gemma4:12b", "fast": "qwen3.5:9b", "note": "16 GB+ VRAM: 12B models at full GPU speed."}
    if vram_mb >= 7500:
        return {"smart": "qwen3.5:9b", "fast": "qwen3.5:4b", "note": "8 GB VRAM: qwen3.5:9b runs 100% on the GPU at 24K context (~6 GB)."}
    if vram_mb >= 5500:
        return {"smart": "qwen3.5:4b", "fast": "qwen3.5:2b", "note": "6 GB VRAM: 4B models stay fully on the GPU."}
    return {"smart": "qwen3.5:2b", "fast": "qwen3.5:0.8b", "note": "Low VRAM: use small models."}
