# Plan

1. **Grundgerüst (ESP32):** WLAN, Display, automatisch durchschaltende Seiten, Gesamtübersicht und eine Konfiguration (WLAN, App-IDs, Tokens, IPs).
2. **Steam:** aktuelle Spielerzahlen für eine Liste von App-IDs
   (`ISteamUserStats/GetNumberOfCurrentPlayers`, kein Key nötig) und der eigene Status
   (`ISteamUser/GetPlayerSummaries`, Feld `gameextrainfo`, braucht API-Key und SteamID), direkt vom ESP32.
3. **PC-Agent (Windows):** stellt aktives Spiel bzw. Programm, CPU, GPU, RAM und Temperaturen per HTTP als JSON im LAN bereit.
4. **Now Playing:** aktueller Song aus HomeRadio (`GET /api/guest/state`) und laufende Kanäle mit Zuschauern aus hometv (`GET /api/channels`).
5. **Home Assistant:** ausgewählte Entities über `GET /api/states/<entity_id>` mit Long-Lived Access Token.
6. **GitHub-Todos:** Quelle noch offen (zugewiesene Issues, bestimmte Repos oder Project-Board).

## Offen

- Welches Board und Display verwendet wird.
- Quelle der GitHub-Todos.
