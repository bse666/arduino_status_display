"""Spiel-Icons für das Display.

Die Icons sind urheberrechtlich geschützt und liegen deshalb nicht im Repo.
Der Agent holt sie zur Laufzeit von deinem eigenen PC bzw. den offiziellen
Quellen, rechnet sie auf die gewünschte Größe herunter und liefert sie an
das Display aus. Reihenfolge der Quellen:

1. eigener Ordner (`icons_dir`): `<prozess>.png` oder `<steam-appid>.png`
2. Icon aus der .exe des laufenden Spiels (nur Windows)
3. Steam-Bild der App-ID (Header, mittig quadratisch zugeschnitten)
4. Rich-Presence-Bild aus Discord (Lanyard)
"""

from __future__ import annotations

import hashlib
import io
import logging
import threading
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

STEAM_HEADERS = (
    "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg",
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg",
)
MAX_SIZE = 256


def icon_key(activity: dict[str, Any]) -> str | None:
    """Kurze ID, die sich ändert, sobald ein anderes Spiel läuft. Das Display
    lädt das Icon nur neu, wenn sich diese ID ändert."""
    if not activity.get("game"):
        return None
    parts = [str(activity.get("game")), str(activity.get("steam_appid") or ""), str(activity.get("game_exe") or "")]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:10]


def _fetch(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "statusagent"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.read(4_000_000)
    except OSError:
        return None


def _exe_icon(exe_path: str | None) -> bytes | None:
    if not exe_path:
        return None
    try:
        from icoextract import IconExtractor  # optional, nur Windows sinnvoll
    except ImportError:
        return None
    try:
        return IconExtractor(exe_path).get_icon().getvalue()
    except Exception:  # keine Icon-Ressource, kein PE usw.
        return None


def _open(data: bytes):
    from PIL import Image

    img = Image.open(io.BytesIO(data))
    if getattr(img, "format", None) == "ICO" and hasattr(img, "ico"):
        # größtes Bild aus der .ico nehmen
        sizes = sorted(img.ico.sizes(), key=lambda s: s[0] * s[1])
        if sizes:
            img.size = sizes[-1]
    img.load()
    return img.convert("RGBA")


def square(img, size: int, background=(0, 0, 0)):
    """Mittig quadratisch zuschneiden, skalieren, Transparenz auf Hintergrund legen."""
    from PIL import Image

    w, h = img.size
    side = min(w, h)
    img = img.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
    img = img.resize((size, size), Image.LANCZOS)
    bg = Image.new("RGBA", img.size, background + (255,))
    bg.alpha_composite(img)
    return bg.convert("RGB")


def to_rgb565(img, big_endian: bool = False) -> bytes:
    """Rohdaten für TFT-Displays (TFT_eSPI pushImage, LVGL usw.)."""
    out = bytearray()
    order = "big" if big_endian else "little"
    raw = img.convert("RGB").tobytes()
    for i in range(0, len(raw), 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        out += (((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)).to_bytes(2, order)
    return bytes(out)


def to_mono(img, threshold: int = 128) -> bytes:
    """1 Bit pro Pixel, zeilenweise, MSB zuerst (OLEDs wie SSD1306, drawBitmap)."""
    gray = img.convert("L")
    w, h = gray.size
    px = gray.load()
    out = bytearray()
    for y in range(h):
        byte, bit = 0, 7
        for x in range(w):
            if px[x, y] >= threshold:
                byte |= 1 << bit
            bit -= 1
            if bit < 0:
                out.append(byte)
                byte, bit = 0, 7
        if bit != 7:
            out.append(byte)
    return bytes(out)


class IconProvider:
    def __init__(self, icons_dir: str = "", fetch=_fetch, exe_icon=_exe_icon) -> None:
        self.icons_dir = Path(icons_dir) if icons_dir else None
        self._fetch = fetch
        self._exe_icon = exe_icon
        self._cache: OrderedDict[str, Any] = OrderedDict()
        self._lock = threading.Lock()

    def _source(self, activity: dict[str, Any]) -> tuple[str, bytes] | None:
        app = (activity.get("game_exe") or "").lower()
        appid = activity.get("steam_appid")
        if self.icons_dir:
            for name in filter(None, [app and Path(app).stem + ".png", appid and f"{appid}.png",
                                      app and app + ".png"]):
                p = self.icons_dir / name
                if p.is_file():
                    return "file", p.read_bytes()
        data = self._exe_icon(activity.get("exe_path"))
        if data:
            return "exe", data
        if appid:
            for url in STEAM_HEADERS:
                data = self._fetch(url.format(appid=appid))
                if data:
                    return "steam", data
        image = ((activity.get("discord") or {}).get("game") or {}).get("image")
        if image:
            data = self._fetch(image)
            if data:
                return "discord", data
        return None

    def image(self, activity: dict[str, Any]):
        """Originalbild (RGBA) zum aktuellen Spiel, mit Cache pro icon_key."""
        key = icon_key(activity)
        if not key:
            return None
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        img = None
        src = self._source(activity)
        if src:
            try:
                img = _open(src[1])
            except Exception:
                log.info("Icon aus %s nicht lesbar", src[0])
        with self._lock:
            self._cache[key] = img
            while len(self._cache) > 32:
                self._cache.popitem(last=False)
        return img

    def render(self, activity: dict[str, Any], size: int, fmt: str) -> tuple[bytes, str] | None:
        img = self.image(activity)
        if img is None:
            return None
        size = max(8, min(MAX_SIZE, size))
        sq = square(img, size)
        if fmt == "rgb565":
            return to_rgb565(sq), "application/octet-stream"
        if fmt == "rgb565be":
            return to_rgb565(sq, big_endian=True), "application/octet-stream"
        if fmt == "mono":
            return to_mono(sq), "application/octet-stream"
        buf = io.BytesIO()
        sq.save(buf, "PNG")
        return buf.getvalue(), "image/png"
