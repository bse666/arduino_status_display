from statusagent.discord import Lanyard, asset_url, merge_into_activity, parse_lanyard

PAYLOAD = {
    "success": True,
    "data": {
        "discord_status": "online",
        "listening_to_spotify": True,
        "spotify": {"song": "Song", "artist": "Artist", "album": "Album"},
        "activities": [
            {"type": 4, "name": "Custom Status", "state": "Feierabend"},
            {"type": 0, "name": "Counter-Strike 2", "details": "Competitive",
             "state": "Mirage 8:5", "timestamps": {"start": 1765594800123},
             "application_id": "42", "assets": {"large_image": "logo"}},
        ],
    },
}


def test_parse_lanyard():
    d = parse_lanyard(PAYLOAD)
    assert d == {
        "status": "online",
        "game": {"name": "Counter-Strike 2", "details": "Competitive", "state": "Mirage 8:5", "since": 1765594800,
                 "image": "https://cdn.discordapp.com/app-assets/42/logo.png"},
        "custom_status": "Feierabend",
        "spotify": {"song": "Song", "artist": "Artist", "album": "Album"},
    }


def test_parse_lanyard_failure_and_idle():
    assert parse_lanyard({"success": False}) is None
    d = parse_lanyard({"success": True, "data": {"discord_status": "idle", "activities": []}})
    assert d["game"] is None and d["spotify"] is None and d["status"] == "idle"


def local(game=None, source=None):
    return {"game": game, "game_source": source, "steam_appid": None, "app": None, "title": None}


def test_merge_adds_rich_presence_to_same_game():
    a = merge_into_activity(local("Counter-Strike 2", "steam"), parse_lanyard(PAYLOAD))
    assert a["game"] == "Counter-Strike 2" and a["game_source"] == "steam"
    assert a["details"] == "Competitive" and a["state"] == "Mirage 8:5"
    assert a["discord"]["status"] == "online"


def test_merge_uses_discord_when_nothing_local():
    a = merge_into_activity(local(), parse_lanyard(PAYLOAD))
    assert a["game"] == "Counter-Strike 2" and a["game_source"] == "discord"


def test_merge_keeps_local_game_without_foreign_details():
    a = merge_into_activity(local("Factorio", "process"), parse_lanyard(PAYLOAD))
    assert a["game"] == "Factorio" and a["details"] is None


def test_merge_without_discord():
    a = merge_into_activity(local("Factorio", "process"), None)
    assert a["discord"] is None and a["details"] is None and a["game"] == "Factorio"


def test_lanyard_caches_and_survives_errors():
    calls = []

    def fetch():
        calls.append(1)
        if len(calls) > 1:
            raise OSError("down")
        return PAYLOAD

    ly = Lanyard("123", min_interval_s=0, fetch=fetch)
    first = ly.get()
    assert first["status"] == "online"
    assert ly.get() == first  # Fehler -> alter Wert
    cached = Lanyard("123", min_interval_s=999, fetch=fetch)
    calls.clear()
    cached.get(); cached.get()
    assert len(calls) == 1


def test_lanyard_disabled_without_id():
    assert Lanyard("", fetch=lambda: PAYLOAD).get() is None


def test_asset_url():
    assert asset_url("1", None) is None
    assert asset_url(None, "abc") is None
    assert asset_url("1", "mp:external/xyz/https/a.png") == "https://media.discordapp.net/external/xyz/https/a.png"
