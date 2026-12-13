"""Konfiguration aus einer JSON-Datei, mit Standardwerten für alles."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    bind: str = "0.0.0.0"
    port: int = 8765
    # Leer = kein Token nötig. Sonst muss der ESP32 ihn als Header
    # "X-Token" oder als ?token=... mitschicken.
    token: str = ""
    # Wie oft (Sekunden) die Werte im Hintergrund neu gesammelt werden.
    interval_s: float = 2.0
    # Fenstertitel können private Dinge enthalten (Mails, Chats), daher aus.
    share_window_title: bool = False
    # Web-Server von LibreHardwareMonitor für Temperaturen; leer = aus.
    lhm_url: str = "http://127.0.0.1:8085/data.json"
    # Prozessname (klein geschrieben) -> Anzeigename, für Spiele ohne Steam.
    games: dict[str, str] = field(default_factory=dict)
    # Discord-User-ID für Lanyard (Spiel, Rich Presence, Spotify); leer = aus.
    discord_user_id: str = ""
    # Spiel-Icons über GET /icon ausliefern (braucht Pillow).
    icons: bool = True
    # Ordner mit eigenen Icons: <prozess>.png oder <steam-appid>.png; leer = keiner.
    icons_dir: str = ""


def load_config(path: str | Path | None) -> Config:
    if not path:
        return Config()
    p = Path(path)
    if not p.exists():
        return Config()
    raw = json.loads(p.read_text(encoding="utf-8"))
    known = {k: v for k, v in raw.items() if k in Config.__dataclass_fields__}
    cfg = Config(**known)
    cfg.games = {k.lower(): v for k, v in (cfg.games or {}).items()}
    cfg.discord_user_id = str(cfg.discord_user_id or "").strip()
    return cfg
