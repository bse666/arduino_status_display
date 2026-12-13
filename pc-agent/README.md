# PC-Agent (Windows)

Ein kleines Programm für den PC, das seinen Status als JSON im Heimnetz bereitstellt.
Das Display fragt es über das Modul „PC-Status“ ab.

## Was geliefert wird

`GET http://<pc-ip>:8765/status`

```json
{
  "uptime_s": 18234,
  "cpu": {"load": 12.5, "cores": 16, "freq_mhz": 4200, "temp": 61.3},
  "ram": {"load": 48.2, "used_mb": 15420, "total_mb": 32000},
  "disks": [{"mount": "C:\\", "load": 71.0, "free_gb": 280.4}],
  "gpu": {"name": "NVIDIA GeForce RTX 4070", "load": 37.0, "temp": 54.0, "mem_used_mb": 2048, "mem_total_mb": 12282},
  "net": {"down_kbps": 830.2, "up_kbps": 95.1},
  "activity": {
    "game": "Counter-Strike 2", "game_source": "steam", "game_exe": "cs2.exe", "steam_appid": 730, "icon": "3f9a1c2b7d",
    "details": "Competitive", "state": "Mirage 8:5",
    "app": "cs2.exe", "title": null,
    "discord": {
      "status": "online", "custom_status": "Feierabend",
      "game": {"name": "Counter-Strike 2", "details": "Competitive", "state": "Mirage 8:5", "since": 1765594800},
      "spotify": null
    }
  },
  "host": "DESKTOP-PC",
  "ts": 1765594800,
  "agent": "0.3.0"
}
```

`activity.icon` ist eine kurze ID des Icons zum laufenden Spiel (oder `null`). Sie ändert
sich, sobald ein anderes Spiel läuft, das Display muss das Icon also nur dann neu laden.

`GET /icon?size=64&format=rgb565` liefert das Icon des laufenden Spiels, quadratisch auf
`size` Pixel (8 bis 256) skaliert:

| `format` | Inhalt | passt zu |
| --- | --- | --- |
| `png` (Standard) | PNG | Browser, Displays mit PNG-Decoder |
| `rgb565` | Rohdaten, 2 Byte pro Pixel, Little Endian | TFT_eSPI `pushImage`, LVGL |
| `rgb565be` | wie oben, Big Endian | Displays, die Big Endian erwarten |
| `mono` | 1 Bit pro Pixel, zeilenweise, MSB zuerst | OLEDs (SSD1306 `drawBitmap`) |

Die Antwort-Header `X-Icon-Id`, `X-Icon-Width` und `X-Icon-Height` beschreiben das Bild.
Ohne laufendes Spiel oder ohne gefundenes Icon kommt `404`.

Woher die Icons kommen: Spiele-Icons sind urheberrechtlich geschützt und liegen deshalb nicht
im Repo. Der Agent holt sie zur Laufzeit, in dieser Reihenfolge:

1. eigener Ordner (`icons_dir`): `<prozess>.png` (z. B. `huntgame.png`) oder `<steam-appid>.png`
2. das Icon aus der .exe des laufenden Spiels
3. das Steam-Headerbild zur App-ID (mittig quadratisch zugeschnitten)
4. das Rich-Presence-Bild aus Discord (wenn Lanyard aktiv ist)

`GET /health` antwortet mit `{"ok": true}` und braucht nie einen Token.

Woher die Werte kommen:

- **Aktives Spiel:** Steam trägt das laufende Spiel in die Registry ein (`RunningAppID`),
  das funktioniert für alle Steam-Spiele ohne Einrichtung. Spiele außerhalb von Steam
  trägst du unter `games` in der `config.json` ein (Prozessname → Anzeigename). Die
  `config.example.json` bringt schon gut 40 bekannte Spiele mit (Hunt: Showdown, Valorant,
  League of Legends, Fortnite, Battle.net-Spiele usw.). Fehlt eins, steht der Prozessname im
  Task-Manager unter „Details“.
- **Discord-Status und Rich Presence (optional):** über [Lanyard](https://github.com/Phineas/lanyard).
  Damit kommen Details aus dem Spiel dazu (`details`, `state`, z. B. Modus, Karte, Spielstand),
  sofern das Spiel sie an Discord meldet, außerdem dein Discord-Status, dein eigener Status-Text
  und Spotify. Erkennt der PC selbst kein Spiel, wird das Spiel aus Discord übernommen
  (`game_source: "discord"`). Einrichtung siehe unten.
- **CPU, RAM, Datenträger, Netzwerk:** über `psutil`.
- **GPU:** über `nvidia-smi`, wenn eine NVIDIA-Karte verbaut ist.
- **Temperaturen:** Windows liefert CPU-Temperaturen nicht von sich aus. Dafür
  [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
  starten und unter *Options → Remote Web Server* aktivieren (Port 8085). Ohne ihn
  sind die Temperaturen `null`, alles andere funktioniert.
- **Fenstertitel:** standardmäßig aus, weil er private Inhalte zeigen kann.
  Mit `"share_window_title": true` einschalten.

## Einrichtung

### Variante A: fertige .exe (empfohlen)

Unter [Releases](https://github.com/bse666/arduino_status_display/releases) die neueste
`statusagent.exe` (mit Konsolenfenster) oder `statusagent-hidden.exe` (ohne Fenster, für den
Autostart) und die `config.example.json` herunterladen. Beides in einen Ordner legen,
`config.example.json` in `config.json` umbenennen, anpassen und die .exe starten.
Für den Autostart eine Verknüpfung auf `statusagent-hidden.exe` in `shell:startup` legen.

### Variante B: mit Python

1. Python 3.10 oder neuer installieren (bei der Installation „Add to PATH“ anhaken).
2. Im Ordner `pc-agent`:
   ```powershell
   pip install .
   copy config.example.json config.json
   ```
3. `config.json` anpassen, vor allem `token` (beliebiges Passwort; leer lassen = ohne Token).
4. Starten: `statusagent --config config.json`
5. Testen im Browser: `http://localhost:8765/status`
6. Die Windows-Firewall fragt beim ersten Start, ob Zugriff aus dem privaten Netz
   erlaubt wird: zulassen. Sonst einmalig in einer Admin-PowerShell:
   ```powershell
   New-NetFirewallRule -DisplayName "statusagent" -Direction Inbound -Protocol TCP -LocalPort 8765 -Action Allow -Profile Private
   ```

### Automatisch mit Windows starten

`Win + R` → `shell:startup` öffnen und dort eine Verknüpfung anlegen mit dem Ziel:

```
pythonw -m statusagent --config C:\Pfad\zu\pc-agent\config.json
```

`pythonw` startet ohne Konsolenfenster.

### Discord-Status über Lanyard

1. Mit deinem Discord-Account dem Lanyard-Server beitreten: https://discord.gg/lanyard
   (solange du dort Mitglied bist, stellt Lanyard deinen Status öffentlich als API bereit).
2. In Discord unter *Einstellungen → Erweitert* den Entwicklermodus einschalten, dann
   Rechtsklick auf deinen Namen → *User-ID kopieren*.
3. Die ID in der `config.json` bei `discord_user_id` eintragen (als Text in Anführungszeichen).

Lanyard wird höchstens alle 10 Sekunden abgefragt. Ist es nicht erreichbar, läuft der Agent
mit der lokalen Erkennung weiter.

## Konfiguration

| Schlüssel | Standard | Bedeutung |
| --- | --- | --- |
| `bind` | `0.0.0.0` | Adresse, auf der gelauscht wird |
| `port` | `8765` | Port |
| `token` | leer | Wenn gesetzt, muss der Token als Header `X-Token` oder `?token=` mitkommen |
| `interval_s` | `2` | Wie oft die Werte neu gesammelt werden |
| `share_window_title` | `false` | Titel des Vordergrundfensters mitsenden |
| `lhm_url` | `http://127.0.0.1:8085/data.json` | LibreHardwareMonitor-Webserver, leer = aus |
| `games` | `{}` | Prozessname → Spielname für Spiele ohne Steam |
| `discord_user_id` | leer | Discord-User-ID für Lanyard, leer = aus |
| `icons` | `true` | Spiel-Icons über `/icon` ausliefern |
| `icons_dir` | leer | Ordner mit eigenen Icons (`<prozess>.png` oder `<steam-appid>.png`) |

## Entwicklung

```bash
pip install -e ".[dev]"
pytest
```

Die Tests laufen auch unter Linux. Die Windows-Teile (Vordergrundfenster, Registry)
liefern dort einfach leere Werte.

## Releases

Ein neues Release entsteht automatisch, wenn auf `main` eine neue Versionsnummer in
`statusagent/__init__.py` steht (Workflow `.github/workflows/pc-agent-release.yml`).
