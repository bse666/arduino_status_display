from statusagent.activity import Foreground, resolve_activity

GAMES = {"factorio.exe": "Factorio"}


def test_steam_game_wins():
    a = resolve_activity(Foreground("chrome.exe", "Mail"), (730, "Counter-Strike 2"), GAMES, set(), False)
    assert a == {"game": "Counter-Strike 2", "game_source": "steam", "steam_appid": 730,
                 "app": "chrome.exe", "title": None}


def test_steam_without_name():
    a = resolve_activity(Foreground(), (570, None), {}, set(), False)
    assert a["game"] == "Steam App 570"


def test_configured_game_in_foreground():
    a = resolve_activity(Foreground("Factorio.exe", "Factorio 2.0"), (None, None), GAMES, set(), True)
    assert a["game"] == "Factorio" and a["game_source"] == "foreground"
    assert a["title"] == "Factorio 2.0"


def test_configured_game_in_background():
    a = resolve_activity(Foreground("explorer.exe", "x"), (None, None), GAMES, {"factorio.exe"}, False)
    assert a["game"] == "Factorio" and a["game_source"] == "process"


def test_no_game_hides_title_by_default():
    a = resolve_activity(Foreground("chrome.exe", "Secret"), (None, None), GAMES, set(), False)
    assert a["game"] is None and a["app"] == "chrome.exe" and a["title"] is None
