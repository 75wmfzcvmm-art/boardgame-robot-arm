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
| Gegen den Roboter | Farbe und Stärke (1–10) wählen, „Partie starten“: Arm scannt das Brett. Nach Ihrem Zug „Ich habe gezogen“: Scan, erkannter Zug mit Sicherheit und Alternativen, „Stimmt“ → Roboter antwortet, scannt neu, parkt | Figurenstand ändert sich erst nach Bestätigung; Erkennung prüft nur erlaubte Züge |
| | „Anderer Zug“ / Zug antippen („Das war mein Zug“) | falls die Erkennung danebenliegt oder ohne Kamera gespielt wird |
| | Kamerablick: entzerrte Draufsicht aus dem Scan, geänderte Felder farbig, erkannter Zug grün | |
| Simulation | „Mensch zieht“ (stellt Figuren nur im Bild um), „Fehlgriff“ (nächster Griff geht daneben) | nur mit `--sim` |
| Status | Greifpunkt, Gelenkwinkel, Versorgung 12 V / 5 V (Spannung, Strom gegen Netzteilgrenze), Servos (°C, V, A, Last, Fehlerbits), letzte Greifkontrolle, Protokoll | Warnfarben ab 55 °C / 60 % Last, 70 % / 90 % Netzteilstrom |

Am Laptop: **Esc = Stopp**, Pfeiltasten und Bild ↑/↓ = Tippen.

## Sicherheit

- **Stopp** geht von jedem verbundenen Gerät, auch von Zuschauern, und wirkt sofort: Der Arm hält an der Ist-Position.
- **Eine Steuerung:** Nur ein Gerät steuert (Leihe), alle anderen schauen zu. Übernehmen geht nur im Stillstand. Nach einem Neuverbinden steuert dasselbe Gerät weiter (Geräteschlüssel).
- **Watchdog:** Die steuernde App schickt alle 0,5 s ein Lebenszeichen. Bleibt es 2,5 s aus (WLAN weg, Bildschirm aus, App im Hintergrund) oder bricht die Verbindung ab, hält der Arm an. Ohne steuernde App startet keine Fahrt.
- **Störfall:** Wird ein Schachzug unterbrochen, ist unklar, wo die Figuren stehen. Dann sind nur *Freifahren* (Greifer auf, senkrecht hoch, ohne Figurenprüfung), Drehmoment aus und das Klären erlaubt: „Zug steht fertig“ oder „Wie vor dem Zug“. Klären geht erst, wenn die Finger über allen Figuren in der Nähe stehen.
- **Echter Arm** nur mit `config/servo_calibration.json` (wie `replay --run`). Die Überwachung aus `arm/hardware.py` läuft immer mit: Schleppfehler > 8°, Doppelantrieb uneinig > 3°, > 65 °C, Last > 85 %.
- **Versorgung:** Vor dem Einschalten prüft der Arm jede Servospannung. STS3215 9,0–13,2 V, STS3032 4,6–6,3 V; ein STS3032 an 12 V oder ein fehlender Mini560 wird mit Klartext abgelehnt. Während der Fahrt hält der Arm an, wenn eine Spannung das Fenster verlässt, ein Servo ein Fehlerbit meldet (Spannung, Winkelsensor, Temperatur, Strom, Überlast) oder die Summe der Ströme einer Schiene 0,6 s über 90 % des Netzteils (5 A) liegt.
- **Greifkontrolle:** 0,15 s nach dem Schließen liest der Arm Position und Last des Greiferservos. Ist der Greifer weiter zu als die Figur minus 0,4 mm oder die Last unter 10 %, war die Figur nicht zwischen den Fingern: Halt, Störfall „Figur nicht gegriffen“. Beide Schwellen am echten Greifer nachmessen (`Limits.grip_min_gap_mm`, `grip_min_load_pct`).
- **Zugang:** Token in `config/remote_token.txt` (nicht im Git). Neues Token: `--new-token`. Wer das Token kennt und den Laptop erreicht, kann den Arm bewegen.
- Ein Software-Halt ersetzt **keinen Not-Aus**. Bei den ersten Fahrten bleibt die Hand am Schalter.

## Protokoll (Version 1)

WebSocket `/ws`, JSON-Textnachrichten, Bilder als Binärnachricht (1. Byte `0x01` Livebild, `0x02` Foto, `0x03` Brett-Draufsicht aus dem Scan, danach JPEG).

App → Server:

| Nachricht | Bedeutung |
| --- | --- |
| `{"type":"hello","token":…,"client_key":…,"name":…}` | erste Nachricht, sonst Abbruch (Code 4001) |
| `{"type":"ping","t":…}` | Lebenszeichen alle 0,5 s, Antwort `pong` (Latenz) |
| `{"type":"video","on":true}` | Livebild an/aus |
| `{"type":"cmd","id":7,"name":…,"args":{…}}` | Befehl, Antwort `{"type":"result","id":7,"ok":…,"data"/"error":…}` kommt, wenn der Arm fertig ist |

Befehle: `control {take, force}`, `stop`, `speed {value}`, `enable`, `disable`, `park`, `scan`, `hover {square}`, `jog {dx,dy,dz,drot}`, `grip {width}`, `move {move}` (UCI oder SAN), `new_game {fen?}`, `resolve {choice: done|undo}`, `replay {game, step}`, `replay_next`, `replay_pause {on}`, `snapshot`; Spiel gegen den Roboter: `play {robot: w|b|off, level}`, `reference`, `detect`, `human_move {move, reply}`, `robot_move {move?}`, `look`; nur Simulation: `sim {miss_grip | human_move}`. Einzelheiten in `PROTOCOL.md` im Branch `gh-pages`.

Server → App: `welcome` (Version, Protokoll, Modus, letzte Meldungen), `state` (10 Hz, nur bei Änderung: Drehmoment, Fahrt mit Fortschritt, Störfall, Pose, Servos mit Strom und Fehlerbits, Versorgung, Greifkontrolle, Brett mit erlaubten Zügen, Replay, Bilderkennung/Spielmodus, Steuernder, Geräte, Partien), `event` (Meldung), `result`, `pong`, `error`.

## Tests

```bash
pytest tests/test_remote_robot.py tests/test_remote_server.py     # Service + Server in der Simulation
pytest tests/test_hardware_checks.py                              # Spannung, Strom, Fehlerbits, Greifkontrolle
pytest tests/test_vision.py tests/test_play.py                    # Marker, Scan, Zugerkennung, Spiel gegen den Roboter
```

Ende-zu-Ende im Browser (Playwright, Handy- und Laptop-Ansicht): siehe `tests/e2e.cjs` im Branch `gh-pages`.

## Bilderkennung: Brett, Zug des Menschen

Ablauf (`src/vision/`):

1. **Marker:** sechs ArUco-Marker (4×4, 30 mm, IDs 0–5) neben dem Brett, je drei pro Seite auf Höhe der Reihengrenzen 2/3, 4/5, 6/7 (`vision/layout.py`). Nicht an den Ecken: Die Türme kippen im Weitwinkelbild nach außen und verdecken dort die Marker. Zwei sichtbare Marker genügen.
2. **Zwei Scanposen** (Greifpunkt 32 cm über dem Brett, x = 320 und 200 mm, Finger quer und geschlossen): Greifergehäuse und Finger hängen unter der Kamera und verdecken in jeder Aufnahme einen Keil zum Roboter hin. Die Software rechnet diesen Bereich aus der Armpose aus (`vision/geometry.py`) und nimmt jedes Feld aus der Aufnahme, in der es frei liegt. In der Simulation sind damit alle 64 Felder sichtbar.
3. **Draufsicht:** Homographie aus allen Markerecken, Brett entzerrt mit 1 px/mm.
4. **Zug:** Farb-/Helligkeitsänderung im inneren Teil jedes Feldes gegen die Referenz von vor dem Zug. Verglichen werden nur die erlaubten Züge (python-chess), auch Rochade, en passant und Umwandlung. Das Ergebnis ist ein Vorschlag mit Sicherheit und Alternativen.

In der Simulation: 38 von 38 Halbzügen einer Partie richtig erkannt, ebenso Rochaden beider Seiten, en passant und Umwandlung am Rand (`tests/test_vision.py`).

Vorbereitung am echten Brett:

- [ ] `python -m vision.markers` → `docs/druck/brettmarker.pdf` und `kalibriertafel.pdf`. Mit 100 % drucken, Kontrollbalken = 100 mm.
- [ ] Marker matt und flach aufkleben, Mitte auf der Reihengrenze, 1 mm neben der Brettkante, Pfeil vom Roboter weg. Abweichende Lage in `config/vision.json` eintragen.
- [ ] Kamera kalibrieren (nur lesend, keine Servobewegung): `python -m vision.calibrate --camera 0` und die Tafel 20× schräg, nah, fern und in alle Bildecken halten. Ziel: Fehler < 0,5 px. Die Datei landet in `config/camera_calibration.json`. Der gemessene Bildwinkel steht in der Ausgabe; weicht er stark von 110° ab, `CameraMount.hfov_deg` anpassen.
- [ ] Erste Erkennung mit Drehmoment aus: Arm von Hand in die Scanpose halten, in der App „Kamerablick“ prüfen (Befehl `look`).
- [ ] Stockfish installieren für den Gegenzug (sonst spielt eine kleine eingebaute Suche): `brew install stockfish` bzw. `sudo apt install stockfish`.

## Offen

- Kamerawinkel und Einbaulage: aus CAD V3.8e (`CameraMount` in `config.py`), Bildwinkel 110° horizontal aus dem Datenblatt (~130° diagonal). Am echten Objektiv mit `vision.calibrate` messen.
- Erkennung bei echtem Licht (Schatten der eigenen Hand, Reflexe auf lackierten Figuren) ist nur in der Simulation getestet. Die Belichtung wird je Draufsicht angeglichen; bei Fehlern „Anderer Zug“ benutzen und Bilder sammeln.
- Am echten Arm prüfen: Bus-Last durch die Telemetrie im Leerlauf (2× pro Sekunde Positionen, 1× Status mit 15 Byte je Servo).
