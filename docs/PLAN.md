# Plan

Das Display ist modular aufgebaut: Jede Datenquelle ist ein Modul, das in der
Konfiguration einzeln an- und abgeschaltet wird. Ein abgeschaltetes Modul
erscheint weder als Seite noch in der Gesamtübersicht und wird nicht abgefragt.

## Schritte

1. **Grundgerüst (ESP32):** WLAN, Display, Modul-System mit automatisch
   durchschaltenden Seiten, Gesamtübersicht mit Icons, NTP-Uhrzeit und eine
   Konfiguration (WLAN, aktive Module und deren Einstellungen).
2. **Modul Steam:** Spielerzahlen für eine Liste von App-IDs
   (`ISteamUserStats/GetNumberOfCurrentPlayers`, kein Key nötig) und der eigene Status
   (`ISteamUser/GetPlayerSummaries`, Feld `gameextrainfo`, API-Key und SteamID nötig).
3. **Modul PC-Status:** liest den PC-Agenten (`pc-agent/`) im LAN: aktives Spiel mit Icon (je nach Displaygröße),
   CPU, GPU, RAM, Temperaturen, Netzwerk.
4. **Modul Now Playing:** aktueller Song aus HomeRadio (`GET /api/guest/state`) und
   laufende Kanäle mit Zuschauern aus hometv (`GET /api/channels`).
5. **Modul Home Assistant:** ausgewählte Entities über `GET /api/states/<entity_id>`
   mit Long-Lived Access Token.
6. **Modul GitHub-Todos:** Quelle noch offen (zugewiesene Issues, bestimmte Repos
   oder Project-Board).

## Weitere optionale Module (später)

- Wetter über Open-Meteo (kein Key nötig)
- Kalender (Google oder ICS-Link)
- GitHub CI-Status und offene Pull Requests
- Erreichbarkeit von Diensten (hometv, HomeRadio, NAS) und Pi-hole-Statistik
- ÖPNV-Abfahrten
- Hardware-Extras: Touch oder Taster zum Blättern, LED-Ampel, Nacht-Dimmen

## Offen

- Welches Board und Display verwendet wird.
- Quelle der GitHub-Todos.
