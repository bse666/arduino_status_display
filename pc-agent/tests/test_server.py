import json
import threading
import urllib.error
import urllib.request

import pytest

from statusagent.collector import Collector
from statusagent.config import Config, load_config
from statusagent.server import make_server


@pytest.fixture
def serve():
    servers = []

    def start(cfg):
        col = Collector(cfg, build=lambda: {"cpu": {"load": 5.0}, "activity": {"game": "Factorio"}})
        col.refresh()
        srv = make_server(col)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    yield start
    for s in servers:
        s.shutdown()
        s.server_close()


def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.status, json.load(r)


def test_status_without_token(serve):
    base = serve(Config(bind="127.0.0.1", port=0))
    assert get(base + "/status") == (200, {"cpu": {"load": 5.0}, "activity": {"game": "Factorio"}})
    assert get(base + "/health") == (200, {"ok": True})


def test_token_required(serve):
    base = serve(Config(bind="127.0.0.1", port=0, token="geheim"))
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/status")
    assert e.value.code == 401
    assert get(base + "/status?token=geheim")[0] == 200
    assert get(base + "/status", {"X-Token": "geheim"})[0] == 200
    assert get(base + "/health")[0] == 200


def test_unknown_path(serve):
    base = serve(Config(bind="127.0.0.1", port=0))
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/nope")
    assert e.value.code == 404


def test_collector_survives_errors():
    def boom():
        raise RuntimeError("x")
    col = Collector(Config(), build=boom)
    col.refresh()
    assert col.status == {}


def test_load_config(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"port": 9000, "games": {"Game.EXE": "Game"}, "unknown": 1}))
    cfg = load_config(p)
    assert cfg.port == 9000 and cfg.games == {"game.exe": "Game"}
    assert load_config(tmp_path / "missing.json").port == 8765


def test_example_config_loads():
    from pathlib import Path
    cfg = load_config(Path(__file__).parent.parent / "config.example.json")
    assert cfg.games["huntgame.exe"] == "Hunt: Showdown 1896"
    assert all(k == k.lower() and k.endswith(".exe") for k in cfg.games)


class FakeIcons:
    def render(self, act, size, fmt):
        return (b"\x00" * size * size * 2, "application/octet-stream") if act.get("game") else None


def test_icon_endpoint_and_private_keys():
    cfg = Config(bind="127.0.0.1", port=0, token="t")
    col = Collector(cfg, build=lambda: {"activity": {"game": "X", "icon": "abc", "_exe_path": "C:/x.exe"}})
    col.refresh()
    srv = make_server(col, icon_provider=FakeIcons())
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert get(base + "/status?token=t")[1] == {"activity": {"game": "X", "icon": "abc"}}
        with urllib.request.urlopen(base + "/icon?token=t&size=16&format=rgb565", timeout=3) as r:
            assert len(r.read()) == 512 and r.headers["X-Icon-Id"] == "abc"
            assert r.headers["X-Icon-Width"] == "16"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/icon?token=t&format=bmp", timeout=3)
        assert e.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/icon", timeout=3)
        assert e.value.code == 401
    finally:
        srv.shutdown(); srv.server_close()
