"""CPU, RAM, Datenträger, Netzwerk (psutil), GPU (nvidia-smi) und
Temperaturen (LibreHardwareMonitor)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from typing import Any

import psutil

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _r(v: float | None, nd: int = 1) -> float | None:
    return None if v is None else round(float(v), nd)


class NetRate:
    """Rechnet die Byte-Zähler von psutil in kbit/s um."""

    def __init__(self) -> None:
        self._last: tuple[float, int, int] | None = None

    def sample(self) -> dict[str, float | None]:
        c = psutil.net_io_counters()
        now = time.monotonic()
        out: dict[str, float | None] = {"down_kbps": None, "up_kbps": None}
        if self._last:
            t0, rx0, tx0 = self._last
            dt = now - t0
            if dt > 0:
                out = {
                    "down_kbps": _r((c.bytes_recv - rx0) * 8 / 1000 / dt),
                    "up_kbps": _r((c.bytes_sent - tx0) * 8 / 1000 / dt),
                }
        self._last = (now, c.bytes_recv, c.bytes_sent)
        return out


def system_stats() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    freq = psutil.cpu_freq()
    disks = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        disks.append({"mount": part.mountpoint, "load": _r(u.percent),
                      "free_gb": _r(u.free / 1e9)})
    return {
        "uptime_s": int(time.time() - psutil.boot_time()),
        "cpu": {
            "load": _r(psutil.cpu_percent(interval=None)),
            "cores": psutil.cpu_count(logical=True),
            "freq_mhz": int(freq.current) if freq else None,
            "temp": None,
        },
        "ram": {
            "load": _r(vm.percent),
            "used_mb": int(vm.used / 2**20),
            "total_mb": int(vm.total / 2**20),
        },
        "disks": disks,
    }


# --- GPU -------------------------------------------------------------------

NVIDIA_QUERY = "name,utilization.gpu,temperature.gpu,memory.used,memory.total"


def parse_nvidia_smi(text: str) -> dict[str, Any] | None:
    """Erste Zeile von `nvidia-smi --query-gpu=... --format=csv,noheader,nounits`."""
    line = next((l for l in text.splitlines() if l.strip()), "")
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 5:
        return None

    def num(s: str) -> float | None:
        try:
            return float(s)
        except ValueError:
            return None

    mem_used, mem_total = num(parts[3]), num(parts[4])
    return {
        "name": parts[0],
        "load": num(parts[1]),
        "temp": num(parts[2]),
        "mem_used_mb": int(mem_used) if mem_used is not None else None,
        "mem_total_mb": int(mem_total) if mem_total is not None else None,
    }


def nvidia_stats() -> dict[str, Any] | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        res = subprocess.run(
            [exe, f"--query-gpu={NVIDIA_QUERY}", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3, creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_nvidia_smi(res.stdout) if res.returncode == 0 else None


# --- Temperaturen über LibreHardwareMonitor ---------------------------------

_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")

# Sensornamen, in dieser Reihenfolge bevorzugt.
CPU_TEMP_NAMES = ("cpu package", "core (tctl/tdie)", "cpu (tctl/tdie)", "core average", "cpu")
GPU_TEMP_NAMES = ("gpu core", "gpu hot spot", "gpu")


def _value(text: str) -> float | None:
    m = _NUM.search(text or "")
    return float(m.group().replace(",", ".")) if m else None


def _walk(node: dict, path: tuple[str, ...]):
    text = str(node.get("Text", ""))
    here = path + (text,)
    children = node.get("Children") or []
    if not children:
        yield here, node
    for child in children:
        yield from _walk(child, here)


def parse_lhm(data: dict) -> dict[str, float | None]:
    """Sucht in der data.json von LibreHardwareMonitor CPU- und GPU-Temperatur."""
    cpu: dict[str, float] = {}
    gpu: dict[str, float] = {}
    for path, leaf in _walk(data, ()):
        lower = [p.lower() for p in path]
        if "temperatures" not in lower:
            continue
        val = _value(str(leaf.get("Value", "")))
        if val is None:
            continue
        name = lower[-1]
        # Hardware-Knoten ist der direkte Elternknoten von "Temperatures".
        hw = lower[lower.index("temperatures") - 1] if lower.index("temperatures") else ""
        is_gpu = any(k in hw for k in ("nvidia", "geforce", "radeon", "amd radeon", "intel arc", "gpu"))
        target = gpu if is_gpu else cpu
        target.setdefault(name, val)

    def pick(found: dict[str, float], names: tuple[str, ...]) -> float | None:
        for n in names:
            if n in found:
                return found[n]
        return None

    return {"cpu": pick(cpu, CPU_TEMP_NAMES), "gpu": pick(gpu, GPU_TEMP_NAMES)}


def lhm_temps(url: str) -> dict[str, float | None]:
    if not url:
        return {"cpu": None, "gpu": None}
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            return parse_lhm(json.load(resp))
    except (OSError, ValueError):
        return {"cpu": None, "gpu": None}


IS_WINDOWS = sys.platform == "win32"
