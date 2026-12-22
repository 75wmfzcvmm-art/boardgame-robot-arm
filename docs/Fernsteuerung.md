# Fernsteuerung: Roboter → Laptop → Handy

Stand 22.12.2026, Branch `feature/fernsteuerung`. Die App liegt im Branch **`gh-pages`** dieses Repos (eigene Historie, nur App-Dateien) und läuft auf GitHub Pages: https://75wmfzcvmm-art.github.io/boardgame-robot-arm/. Der Server liegt hier in `src/remote/`.

## Aufbau

```mermaid
flowchart LR
  subgraph Roboter
    S[9 Servos<br>STS3215 / STS3032] --- A[Waveshare<br>Bus-Adapter]
    K[UVC-Kamera<br>an der Hand]
  end
  subgraph Laptop["Laptop: python -m remote.server"]
    R[Robot-Service<br>Planer + Kollisionsprüfung<br>Stopp, Watchdog]
    C[Kamera<br>OpenCV oder Simulation]
    W[WebSocket-Server<br>Token, Steuer-Leihe]
    R --- W
    C --- W
  end
  subgraph Handy["Handy / Browser"]
    P[App, Branch gh-pages<br>Bild, Befehle, Schach]
  end
  A -- USB --> R
  K -- USB --> C
  W <-- "WLAN: ws://  ·  unterwegs: wss:// (Tailscale)" --> P
```

| Schicht | Wo | Aufgabe |
| --- | --- | --- |
| Roboter | Servos am Bus-Adapter, Kamera | nur USB zum Laptop, keine eigene Logik |
| Robot-Service | `src/remote/robot.py` | besitzt den Bus allein (ein Thread), plant jeden Befehl mit dem vorhandenen Planer (jede Pose im 20-ms-Raster auf Kollisionen geprüft), fährt, überwacht |
| Kamera | `src/remote/camera.py` | echte Kamera per OpenCV (MJPG, bis 1080p) oder berechnete Sicht der Handkamera in der Simulation |
| Server | `src/remote/server.py` | WebSocket `/ws`: Zustand 10×/s, Ereignisse, Befehle, JPEG-Bilder; liefert die App auch selbst aus |
| App | Branch `gh-pages` | PWA, ohne Build-Schritt; Handy hoch, Laptop breit; hell und dunkel |

## Start

```bash
pip install -e .[remote]            # mit echter Kamera: pip install -e .[remote,camera]
git clone -b gh-pages https://github.com/75wmfzcvmm-art/boardgame-robot-arm ../robot-arm-remote   # App neben dieses Repo
cd src
python -m remote.server --sim                   # ohne Arm: FakeBus + simulierte Kamera
python -m remote.server --sim --camera 0        # ohne Arm, aber echte Kamera testen
python -m remote.server --port COM3 --camera 0  # echter Arm (Kalibrierung nötig)
```

Das Terminal zeigt den Link mit Token und einen QR-Code. Im selben WLAN: Link am Handy öffnen. Die App kommt dann direkt vom Laptop.

### Von GitHub Pages oder unterwegs (HTTPS)

Eine HTTPS-Seite darf keine `ws://`-Verbindung öffnen. Am einfachsten ist [Tailscale](https://tailscale.com) auf Laptop und Handy:

```bash
tailscale serve --bg 8765
```

```bash
python -m remote.server --port COM3 --host 127.0.0.1 --public-url https://<laptop>.<tailnet>.ts.net
```

Das Terminal zeigt dann den Kopplungslink für die GitHub-App (`…github.io/boardgame-robot-arm/#server=wss://…&token=…`). Die Verbindung bleibt im eigenen Tailnet, im Internet ist nichts offen. **Keine Portfreigabe am Router einrichten.**

Andere Wege: `--cert`/`--key` für ein eigenes Zertifikat (das Handy muss ihm vertrauen) oder die App einfach vom Laptop im WLAN öffnen.

## Befehle in der App

| Bereich | Befehl | Prüfungen |
| --- | --- | --- |
| Arm | Drehmoment ein/aus | Einschalten: Servos antworten, Doppelantriebe einig, Anfahrt in die Parkposition auf Kollisionen geprüft (sonst bleibt der Arm aus). Ausschalten nur im Stillstand |
| | Parken, Scanpose (Kamera über Brettmitte, 32 cm) | Bahn wie bei jedem Zug geprüft |
| | Tempo 10–100 % | höchstens 1,0 (wie `--speed`) |
| Tippen | X/Y relativ zum Kamerabild, Z, Greifer ±15° drehen; 2/10/30 mm | max. 50 mm/45° je Schritt, Kollisionsprüfung, Finger nie tiefer als 3 mm über dem Brett |
| Greifer | öffnen, schließen, Öffnung in mm | Finger gegen Nachbarfiguren geprüft |
| Schach | Feld antippen: „Über e4 fahren“ (Finger 15 mm über Figur/Brett) | |
| | Zug antippen: von → nach (erlaubte Ziele markiert), Umwandlung wählbar | nur erlaubte Züge (python-chess); Schlagen, Rochade, en passant, Umwandlung wie im Replay |
| | Neue Partie (Grundstellung) | Bediener bestätigt, dass die Figuren so stehen |
| | Partie nachspielen (`games/*.pgn`), schrittweise oder am Stück, Pause | startet nur aus der Anfangsstellung; jeder Halbzug wird live geplant (1–2 s) |
| Kamera | Livebild (10 fps), Foto in voller Auflösung, Fadenkreuz, Vollbild | |
| Status | Greifpunkt, Gelenkwinkel, Servos (°C, V, Last), Protokoll | Warnfarben ab 55 °C / 60 % Last |

Am Laptop: **Esc = Stopp**, Pfeiltasten und Bild ↑/↓ = Tippen.

## Sicherheit

- **Stopp** geht von jedem verbundenen Gerät, auch von Zuschauern, und wirkt sofort: Der Arm hält an der Ist-Position.
- **Eine Steuerung:** Nur ein Gerät steuert (Leihe), alle anderen schauen zu. Übernehmen geht nur im Stillstand. Nach einem Neuverbinden steuert dasselbe Gerät weiter (Geräteschlüssel).
- **Watchdog:** Die steuernde App schickt alle 0,5 s ein Lebenszeichen. Bleibt es 2,5 s aus (WLAN weg, Bildschirm aus, App im Hintergrund) oder bricht die Verbindung ab, hält der Arm an. Ohne steuernde App startet keine Fahrt.
- **Störfall:** Wird ein Schachzug unterbrochen, ist unklar, wo die Figuren stehen. Dann sind nur *Freifahren* (Greifer auf, senkrecht hoch, ohne Figurenprüfung), Drehmoment aus und das Klären erlaubt: „Zug steht fertig“ oder „Wie vor dem Zug“. Klären geht erst, wenn die Finger über allen Figuren in der Nähe stehen.
- **Echter Arm** nur mit `config/servo_calibration.json` (wie `replay --run`). Die Überwachung aus `arm/hardware.py` läuft immer mit: Schleppfehler > 8°, Doppelantrieb uneinig > 3°, > 65 °C, Last > 85 %.
- **Zugang:** Token in `config/remote_token.txt` (nicht im Git). Neues Token: `--new-token`. Wer das Token kennt und den Laptop erreicht, kann den Arm bewegen.
- Ein Software-Halt ersetzt **keinen Not-Aus**. Bei den ersten Fahrten bleibt die Hand am Schalter.

## Protokoll (Version 1)

WebSocket `/ws`, JSON-Textnachrichten, Bilder als Binärnachricht (1. Byte `0x01` Livebild, `0x02` Foto, danach JPEG).

App → Server:

| Nachricht | Bedeutung |
| --- | --- |
| `{"type":"hello","token":…,"client_key":…,"name":…}` | erste Nachricht, sonst Abbruch (Code 4001) |
| `{"type":"ping","t":…}` | Lebenszeichen alle 0,5 s, Antwort `pong` (Latenz) |
| `{"type":"video","on":true}` | Livebild an/aus |
| `{"type":"cmd","id":7,"name":…,"args":{…}}` | Befehl, Antwort `{"type":"result","id":7,"ok":…,"data"/"error":…}` kommt, wenn der Arm fertig ist |

Befehle: `control {take, force}`, `stop`, `speed {value}`, `enable`, `disable`, `park`, `scan`, `hover {square}`, `jog {dx,dy,dz,drot}`, `grip {width}`, `move {move}` (UCI oder SAN), `new_game {fen?}`, `resolve {choice: done|undo}`, `replay {game, step}`, `replay_next`, `replay_pause {on}`, `snapshot`.

Server → App: `welcome` (Version, Protokoll, Modus, letzte Meldungen), `state` (10 Hz, nur bei Änderung: Drehmoment, Fahrt mit Fortschritt, Störfall, Pose, Servos, Brett mit erlaubten Zügen, Replay, Steuernder, Geräte, Partien), `event` (Meldung), `result`, `pong`, `error`.

## Tests

```bash
pytest tests/test_remote_robot.py tests/test_remote_server.py     # Service + Server in der Simulation
```

Ende-zu-Ende im Browser (Playwright, Handy- und Laptop-Ansicht): siehe `tests/e2e.cjs` im Branch `gh-pages`.

## Offen

- Bildauswertung (Brett und Figuren erkennen) fehlt noch (Roadmap Phase 2). Die Kamera liefert bisher nur das Bild.
- Einbaulage der Kamera in der Simulation ist geschätzt (`CAM_*` in `camera.py`).
- Am echten Arm prüfen: Bus-Last durch die Telemetrie im Leerlauf (2× pro Sekunde Positionen, 1× Status).
