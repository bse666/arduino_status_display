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
    try:
        exe = psutil.Process(pid.value).name()
    except (psutil.Error, ValueError):
        exe = None
    return Foreground(exe=exe, title=buf.value or None)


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


def resolve_activity(
    fg: Foreground,
    steam: tuple[int | None, str | None],
    games: dict[str, str],
    running: set[str],
    share_title: bool,
) -> dict[str, Any]:
    """Reine Logik ohne Systemzugriff, damit sie testbar ist."""
    appid, steam_name = steam
    game = None
    source = None
    if appid:
        game, source = steam_name or f"Steam App {appid}", "steam"
    else:
        exe = (fg.exe or "").lower()
        if exe in games:
            game, source = games[exe], "foreground"
        else:
            # Spiel läuft, ist aber gerade nicht im Vordergrund (z. B. Alt-Tab).
            for proc, name in games.items():
                if proc in running:
                    game, source = name, "process"
                    break
    return {
        "game": game,
        "game_source": source,
        "steam_appid": appid,
        "app": fg.exe,
        "title": fg.title if share_title else None,
    }


def activity(games: dict[str, str], share_title: bool) -> dict[str, Any]:
    fg = foreground_window()
    steam = steam_running_app()
    running = running_exes() if games and not steam[0] else set()
    return resolve_activity(fg, steam, games, running, share_title)
