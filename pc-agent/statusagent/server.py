"""Kleiner HTTP-Server: GET /status liefert JSON, GET /health liefert ok."""

from __future__ import annotations

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .collector import Collector

ICON_FORMATS = ("png", "rgb565", "rgb565be", "mono")


def make_server(collector: Collector, icon_provider=None) -> ThreadingHTTPServer:
    cfg = collector.cfg
    if icon_provider is None and cfg.icons:
        try:
            from .icons import IconProvider
            import PIL  # noqa: F401
            icon_provider = IconProvider(cfg.icons_dir)
        except ImportError:
            icon_provider = None

    class Handler(BaseHTTPRequestHandler):
        server_version = "statusagent"

        def log_message(self, fmt, *args):  # kein Log pro Anfrage
            pass

        def _send(self, code: int, body: dict) -> None:
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send_bytes(code, data, "application/json; charset=utf-8")

        def _send_bytes(self, code: int, data: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self, query: dict) -> bool:
            if not cfg.token:
                return True
            given = self.headers.get("X-Token") or (query.get("token") or [""])[0]
            return hmac.compare_digest(given.encode(), cfg.token.encode())

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/health":
                return self._send(200, {"ok": True})
            query = parse_qs(url.query)
            if url.path in ("/status", "/icon") and not self._authorized(query):
                return self._send(401, {"error": "token"})
            if url.path == "/status":
                return self._send(200, collector.status)
            if url.path == "/icon":
                return self._icon(query)
            return self._send(404, {"error": "not found"})

        def _icon(self, query: dict) -> None:
            if icon_provider is None:
                return self._send(404, {"error": "icons disabled"})
            fmt = (query.get("format") or ["png"])[0]
            if fmt not in ICON_FORMATS:
                return self._send(400, {"error": "format", "allowed": list(ICON_FORMATS)})
            try:
                size = int((query.get("size") or ["64"])[0])
            except ValueError:
                return self._send(400, {"error": "size"})
            act = collector.activity
            res = icon_provider.render(act, size, fmt)
            if res is None:
                return self._send(404, {"error": "no icon"})
            data, ctype = res
            real = max(8, min(256, size))
            return self._send_bytes(200, data, ctype, {
                "X-Icon-Id": str(act.get("icon") or ""),
                "X-Icon-Width": str(real), "X-Icon-Height": str(real),
            })

    return ThreadingHTTPServer((cfg.bind, cfg.port), Handler)
