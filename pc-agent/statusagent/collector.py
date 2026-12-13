"""Sammelt alle Werte im Hintergrund, damit Anfragen sofort beantwortet werden."""

from __future__ import annotations

import logging
import socket
import threading
import time
from typing import Any, Callable

from . import __version__, activity, discord, hardware, icons
from .config import Config

log = logging.getLogger(__name__)


def build_status(cfg: Config, net: hardware.NetRate, lanyard: discord.Lanyard) -> dict[str, Any]:
    status = hardware.system_stats()
    temps = hardware.lhm_temps(cfg.lhm_url)
    status["cpu"]["temp"] = temps["cpu"]
    gpu = hardware.nvidia_stats()
    if gpu is not None and gpu.get("temp") is None:
        gpu["temp"] = temps["gpu"]
    if gpu is None and temps["gpu"] is not None:
        gpu = {"name": None, "load": None, "temp": temps["gpu"], "mem_used_mb": None, "mem_total_mb": None}
    status["gpu"] = gpu
    status["net"] = net.sample()
    act = discord.merge_into_activity(
        activity.activity(cfg.games, cfg.share_window_title), lanyard.get())
    act["icon"] = icons.icon_key(act) if cfg.icons else None
    status["activity"] = act
    status["host"] = socket.gethostname()
    status["ts"] = int(time.time())
    status["agent"] = __version__
    return status


class Collector:
    def __init__(self, cfg: Config, build: Callable[[], dict[str, Any]] | None = None) -> None:
        self.cfg = cfg
        self._net = hardware.NetRate()
        self._lanyard = discord.Lanyard(cfg.discord_user_id)
        self._build = build or (lambda: build_status(cfg, self._net, self._lanyard))
        self._lock = threading.Lock()
        self._status: dict[str, Any] = {}
        self._stop = threading.Event()

    def refresh(self) -> None:
        try:
            s = self._build()
        except Exception:  # ein Fehler darf den Agenten nicht beenden
            log.exception("Sammeln fehlgeschlagen")
            return
        with self._lock:
            self._status = s

    @property
    def status(self) -> dict[str, Any]:
        """Öffentlicher Status ohne interne Schlüssel (führender Unterstrich)."""
        with self._lock:
            return _public(self._status)

    @property
    def activity(self) -> dict[str, Any]:
        """Aktivität inklusive interner Schlüssel, z. B. für Icons."""
        with self._lock:
            return dict(self._status.get("activity") or {})

    def start(self) -> None:
        self.refresh()
        threading.Thread(target=self._loop, daemon=True, name="collector").start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.cfg.interval_s):
            self.refresh()


def _public(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _public(v) for k, v in value.items() if not str(k).startswith("_")}
    if isinstance(value, list):
        return [_public(v) for v in value]
    return value
