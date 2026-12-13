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
  "activity": {"game": "Counter-Strike 2", "game_source": "steam", "steam_appid": 730, "app": "cs2.exe", "title": null},
  "host": "DESKTOP-PC",
  "ts": 1765594800,
  "agent": "0.1.0"
}
```

`GET /health` antwortet mit `{"ok": true}` und braucht nie einen Token.

Woher die Werte kommen:

- **Aktives Spiel:** Steam trägt das laufende Spiel in die Registry ein (`RunningAppID`),
  das funktioniert für alle Steam-Spiele ohne Einrichtung. Spiele außerhalb von Steam
  trägst du unter `games` in der `config.json` ein (Prozessname → Anzeigename).
- **CPU, RAM, Datenträger, Netzwerk:** über `psutil`.
- **GPU:** über `nvidia-smi`, wenn eine NVIDIA-Karte verbaut ist.
- **Temperaturen:** Windows liefert CPU-Temperaturen nicht von sich aus. Dafür
  [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
  starten und unter *Options → Remote Web Server* aktivieren (Port 8085). Ohne ihn
  sind die Temperaturen `null`, alles andere funktioniert.
- **Fenstertitel:** standardmäßig aus, weil er private Inhalte zeigen kann.
  Mit `"share_window_title": true` einschalten.

## Einrichtung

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

## Entwicklung

```bash
pip install -e ".[dev]"
pytest
```

Die Tests laufen auch unter Linux. Die Windows-Teile (Vordergrundfenster, Registry)
liefern dort einfach leere Werte.
