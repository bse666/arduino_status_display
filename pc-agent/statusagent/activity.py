"""Was läuft gerade im Vordergrund, und ist es ein Spiel?

Unter Windows: Steam schreibt die App-ID des laufenden Spiels nach
HKCU\\Software\\Valve\\Steam\\RunningAppID und den Namen nach
HKCU\\Software\\Valve\\Steam\\Apps\\<id>\\Name. Für Spiele ohne Steam
wird der Prozess des Vordergrundfensters mit der Liste in der
Konfiguration verglichen.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any

import psutil


@dataclass
class Foreground:
    exe: str | None = None
    title: str | None = None
    exe_path: str | None = None


def foreground_window() -> Foreground:
    if sys.platform != "win32":
        return Foreground()
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return Foreground()
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe = exe_path = None
    try:
        proc = psutil.Process(pid.value)
        exe = proc.name()
        exe_path = proc.exe()
    except (psutil.Error, ValueError, OSError):
        pass
    return Foreground(exe=exe, title=buf.value or None, exe_path=exe_path)


def steam_running_app() -> tuple[int | None, str | None]:
    if sys.platform != "win32":
        return None, None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            appid = int(winreg.QueryValueEx(k, "RunningAppID")[0])
    except (OSError, ValueError):
        return None, None
    if appid <= 0:
        return None, None
    name = None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Valve\Steam\Apps\{appid}") as k:
            name = str(winreg.QueryValueEx(k, "Name")[0]) or None
    except OSError:
        pass
    return appid, name


def running_exes() -> set[str]:
    names = set()
    for p in psutil.process_iter(["name"]):
        n = p.info.get("name")
        if n:
            names.add(n.lower())
    return names


def process_path(exe_name: str) -> str | None:
    for p in psutil.process_iter(["name", "exe"]):
        if (p.info.get("name") or "").lower() == exe_name:
            return p.info.get("exe")
    return None


def _is_steam_game_path(path: str | None) -> bool:
    return bool(path) and "steamapps" in path.lower().replace("/", "\\").split("\\")


def resolve_activity(
    fg: Foreground,
    steam: tuple[int | None, str | None],
    games: dict[str, str],
    running: set[str],
    share_title: bool,
) -> dict[str, Any]:
    """Reine Logik ohne Systemzugriff, damit sie testbar ist.

    Schlüssel mit führendem Unterstrich sind intern und werden nicht ausgeliefert.
    """
    appid, steam_name = steam
    game = source = game_exe = exe_path = None
    fg_exe = (fg.exe or "").lower()
    if appid:
        game, source = steam_name or f"Steam App {appid}", "steam"
        if _is_steam_game_path(fg.exe_path):
            game_exe, exe_path = fg_exe, fg.exe_path
    elif fg_exe in games:
        game, source, game_exe, exe_path = games[fg_exe], "foreground", fg_exe, fg.exe_path
    else:
        # Spiel läuft, ist aber gerade nicht im Vordergrund (z. B. Alt-Tab).
        for proc, name in games.items():
            if proc in running:
                game, source, game_exe = name, "process", proc
                break
    return {
        "game": game,
        "game_source": source,
        "game_exe": game_exe,
        "steam_appid": appid,
        "app": fg.exe,
        "title": fg.title if share_title else None,
        "_exe_path": exe_path,
    }


def activity(games: dict[str, str], share_title: bool) -> dict[str, Any]:
    fg = foreground_window()
    steam = steam_running_app()
    running = running_exes() if games and not steam[0] else set()
    act = resolve_activity(fg, steam, games, running, share_title)
    if act["game_source"] == "process" and act["game_exe"]:
        act["_exe_path"] = process_path(act["game_exe"])
    return act
