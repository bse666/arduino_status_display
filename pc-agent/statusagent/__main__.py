"""Start: python -m statusagent [--config config.json]"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .collector import Collector
from .config import load_config
from .server import make_server


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="statusagent", description=__doc__)
    ap.add_argument("--config", default=str(Path.cwd() / "config.json"),
                    help="Pfad zur config.json (Standard: ./config.json)")
    ap.add_argument("--port", type=int, help="Port überschreiben")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    if args.port:
        cfg.port = args.port

    collector = Collector(cfg)
    collector.start()
    server = make_server(collector)
    logging.info("statusagent läuft auf http://%s:%d/status", cfg.bind, cfg.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        collector.stop()
        server.server_close()


if __name__ == "__main__":
    main()
