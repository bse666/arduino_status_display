"""Kleiner HTTP-Server: GET /status liefert JSON, GET /health liefert ok."""

from __future__ import annotations

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .collector import Collector


def make_server(collector: Collector) -> ThreadingHTTPServer:
    cfg = collector.cfg

    class Handler(BaseHTTPRequestHandler):
        server_version = "statusagent"

        def log_message(self, fmt, *args):  # kein Log pro Anfrage
            pass

        def _send(self, code: int, body: dict) -> None:
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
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
            if url.path == "/status":
                if not self._authorized(parse_qs(url.query)):
                    return self._send(401, {"error": "token"})
                return self._send(200, collector.status)
            return self._send(404, {"error": "not found"})

    return ThreadingHTTPServer((cfg.bind, cfg.port), Handler)
