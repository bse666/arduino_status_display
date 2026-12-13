"""Discord-Status über Lanyard (https://github.com/Phineas/lanyard).

Voraussetzung: Der Discord-Account ist dem Lanyard-Server beigetreten
(https://discord.gg/lanyard). Dann liefert
https://api.lanyard.rest/v1/users/<discord_id> Spiel, Rich-Presence-Details
und Spotify.
"""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Any

LANYARD_URL = "https://api.lanyard.rest/v1/users/{id}"

# Discord-Aktivitätstypen
PLAYING, STREAMING, LISTENING, WATCHING, CUSTOM, COMPETING = 0, 1, 2, 3, 4, 5


def parse_lanyard(payload: dict) -> dict[str, Any] | None:
    """Macht aus der Lanyard-Antwort ein kleines, displayfreundliches Objekt."""
    if not payload.get("success"):
        return None
    data = payload.get("data") or {}
    activities = data.get("activities") or []

    game = next((a for a in activities if a.get("type") in (PLAYING, COMPETING)), None)
    custom = next((a for a in activities if a.get("type") == CUSTOM), None)

    out: dict[str, Any] = {
        "status": data.get("discord_status"),
        "game": None,
        "custom_status": (custom or {}).get("state"),
        "spotify": None,
    }
    if game:
        start = (game.get("timestamps") or {}).get("start")
        out["game"] = {
            "name": game.get("name"),
            "details": game.get("details"),
            "state": game.get("state"),
            "since": int(start / 1000) if start else None,
            "image": asset_url(game.get("application_id"), (game.get("assets") or {}).get("large_image")),
        }
    if data.get("listening_to_spotify") and data.get("spotify"):
        sp = data["spotify"]
        out["spotify"] = {"song": sp.get("song"), "artist": sp.get("artist"), "album": sp.get("album")}
    return out


def asset_url(application_id: str | None, image: str | None) -> str | None:
    """URL des großen Rich-Presence-Bilds (meist das Spiel-Logo)."""
    if not image:
        return None
    if image.startswith("mp:"):
        return "https://media.discordapp.net/" + image[3:]
    if application_id:
        return f"https://cdn.discordapp.com/app-assets/{application_id}/{image}.png"
    return None


class Lanyard:
    """Fragt Lanyard höchstens alle `min_interval_s` Sekunden ab."""

    def __init__(self, user_id: str, min_interval_s: float = 10.0, fetch=None) -> None:
        self.user_id = user_id
        self.min_interval_s = min_interval_s
        self._fetch = fetch or self._http
        self._last_t = 0.0
        self._last: dict[str, Any] | None = None

    def _http(self) -> dict:
        req = urllib.request.Request(LANYARD_URL.format(id=self.user_id),
                                     headers={"User-Agent": "statusagent"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.load(resp)

    def get(self) -> dict[str, Any] | None:
        if not self.user_id:
            return None
        now = time.monotonic()
        if self._last_t and now - self._last_t < self.min_interval_s:
            return self._last
        self._last_t = now
        try:
            self._last = parse_lanyard(self._fetch())
        except (OSError, ValueError):
            # Netz weg oder Lanyard nicht erreichbar: alten Wert behalten.
            pass
        return self._last


def merge_into_activity(activity: dict[str, Any], discord: dict[str, Any] | None) -> dict[str, Any]:
    """Ergänzt die lokale Erkennung um Discord-Daten.

    Ist lokal kein Spiel erkannt, übernimmt das Discord-Spiel. Details und
    State (Rich Presence) kommen dazu, wenn Discord dasselbe Spiel meldet
    oder lokal nichts erkannt wurde.
    """
    activity = dict(activity)
    activity.setdefault("details", None)
    activity.setdefault("state", None)
    activity["discord"] = discord
    dgame = (discord or {}).get("game")
    if not dgame:
        return activity
    local = activity.get("game")
    if not local:
        activity["game"] = dgame["name"]
        activity["game_source"] = "discord"
    if not local or _same_game(local, dgame["name"]):
        activity["details"] = dgame.get("details")
        activity["state"] = dgame.get("state")
    return activity


def _same_game(a: str | None, b: str | None) -> bool:
    norm = lambda s: "".join(ch for ch in (s or "").lower() if ch.isalnum())
    return bool(a and b) and (norm(a) == norm(b) or norm(a) in norm(b) or norm(b) in norm(a))
