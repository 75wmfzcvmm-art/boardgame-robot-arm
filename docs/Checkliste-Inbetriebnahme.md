# Checkliste Inbetriebnahme

Stand 5.12.2026, Branch `feature/schach-replay`. Grundlage: [Software-Anleitung](Software-Anleitung.md), Abschnitte *Inbetriebnahme*, *Sicherheit* und *Annahmen*.

Alle Befehle laufen in `src/` mit aktivierter `.venv`. `PORT` steht für den Port des Waveshare Bus Servo Adapter (A), siehe Schritt 0. **Gib `--port PORT` bei jedem Befehl an.** Die Kalibrierdatei speichert den Port nicht, der Standard ist `/dev/ttyUSB0`. Unter Windows passt der nie, unter Linux nur beim CH340.

Mein Port: `____________`

## 0. Vorbereitung

- [ ] Software: `pip install -e .[dev]`, dann `pytest` (alle Tests grün)
- [ ] Trockenlauf ohne Hardware:
  `python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --dry-run --step --speed 20 --plies 3`
- [ ] Animation angeschaut: `cd web && python -m http.server 8000`, dann <http://localhost:8000/replay.html>
- [ ] Adapter **ohne** Servos per USB anstecken und den Port finden:
  `python -m serial.tools.list_ports -v` (einmal vor und einmal nach dem Anstecken; der neue Eintrag ist der Adapter)

  | Chip | USB-ID (`hwid`) | Windows | Linux | macOS |
  | --- | --- | --- | --- | --- |
  | CH343 (neuere Adapter) | `VID:PID=1A86:55D3` | `COMx`, „USB-SERIAL CH343“; Treiber CH343SER von WCH, falls nur „Unbekanntes Gerät“ | `/dev/ttyACM0` (Kernel-Treiber `cdc_acm`, kein Extra-Treiber) | `/dev/cu.usbmodem…` (ab macOS 11 meist ohne Treiber) |
  | CH340 (ältere Adapter) | `VID:PID=1A86:7523` | `COMx`, „USB-SERIAL CH340“; Treiber CH341SER, falls nötig | `/dev/ttyUSB0` (Kernel-Treiber `ch341`) | `/dev/cu.wchusbserial…` oder `/dev/cu.usbserial-…` |

  Unter Linux den Benutzer in die Gruppe `dialout` aufnehmen (`sudo usermod -aG dialout $USER`, danach neu anmelden), sonst gibt es „Permission denied“.
- [ ] Netzteile: 12 V für STS3215 (Mean Well GST60A12, 5 A – **laut Einkaufsliste noch nicht gekauft**), 5 V für STS3032 über den Mini560 Pro (5 V / 5 A). Mini560 **vor** dem Anschließen der STS3032 mit dem Multimeter auf 4,8–6,0 V prüfen.
- [ ] Gemeinsamer Bus: Signal und Masse (GND) aller Servos verbunden, die Plus-Leitungen getrennt: Servos 1–6 an 12 V, 7–9 nur an 5 V. Die Software lehnt `enable` ab, wenn ein STS3032 über 6,3 V meldet.
- [ ] Basis festgeschraubt, Not-Aus (Schalter/Netzstecker) in Reichweite

## 1. IDs vergeben (immer nur EIN Servo am Bus)

Neue Servos melden sich mit ID 1. Jeden einzeln anschließen und umnummerieren:

| Servo | Gelenk | Typ | Untersetzung | Befehl |
| --- | --- | --- | --- | --- |
| 1 | Basis | STS3215 12 V | 1:1 | bleibt 1 (nur mit `scan` prüfen) |
| 2, 3 | Schulter (doppelt) | STS3215 12 V | 1:3 | `python -m arm.calibrate set-id 1 2 --port PORT` / `set-id 1 3` |
| 4, 5 | Ellbogen (doppelt) | STS3215 12 V | 1:1,5 | `set-id 1 4` / `set-id 1 5` |
| 6 | Unterarm drehen (bleibt 0) | STS3215 12 V | 1:1 | `set-id 1 6` |
| 7 | Nicken | STS3032 5 V | 1:1 | `set-id 1 7` |
| 8 | Rollen | STS3032 5 V | 1:1 | `set-id 1 8` |
| 9 | Greifer, Ritzel m1 z24 | STS3032 5 V | 34 Ticks/mm | `set-id 1 9` |

- [ ] Alle IDs vergeben und jeden Servo beschriftet

## 2. Scan (nur lesend)

- [ ] `python -m arm.calibrate scan --port PORT`
- [ ] Gefunden: genau 1–9
- [ ] Spannungen plausibel: STS3215 ca. 12 V, STS3032 ca. 5 V, Temperaturen bei Raumtemperatur
- [ ] Keine Fehlerbits in der Ausgabe (Spannung, Winkelsensor, Temperatur, Strom, Überlast). Die App zeigt sie im Status in Rot neben dem Gelenk.

## 3. Drehrichtung (bewegt Servos, schreibt `config/servo_calibration.json`)

- [ ] Arm abstützen, Hand am Not-Aus
- [ ] `python -m arm.calibrate direction --port PORT`: jeder Servo dreht nacheinander um 10° am Gelenk, du bestätigst die Richtung mit j/n
- [ ] Bei den Doppelantrieben (2+3, 4+5) läuft der Partner drehmomentfrei über den Riemen mit, das ist so gewollt

## 4. Nullpunkt (Drehmoment aus, schreibt die Kalibrierdatei)

- [ ] Kalibrierpose: Basis 0°, Oberarm senkrecht (Schulter 90°), Unterarm waagrecht nach vorn (Ellbogen −90°), Greifer senkrecht nach unten (Nicken −90°), Finger quer zum Arm (Rollen 0°), Greifer ganz zu. Am einfachsten mit gedruckter 90°-Lehre.
- [ ] `python -m arm.calibrate zero --port PORT`
- [ ] Jede Zeile zeigt `ok`. Bei `AUSSERHALB 0..4095`: Horn bzw. Riemenscheibe um einen Zahn versetzen oder die Gelenkgrenze enger setzen, dann `zero` wiederholen.

## 5. Show (Drehmoment aus, nur lesend)

- [ ] `python -m arm.calibrate show --port PORT`, den Arm von Hand bewegen
- [ ] Gelenkwinkel plausibel; Greifpunkt an mehreren Stellen mit dem Lineal gegenprüfen (Ziel ±3 mm)
- [ ] Doppelantriebe zeigen denselben Winkel (sonst bricht `--run` mit „Doppelantrieb uneinig > 3°“ ab)

## 6. Brett einlernen (Drehmoment aus, schreibt `config/board_calibration.json`)

- [ ] `python -m arm.calibrate board --port PORT`
- [ ] Greifer zu, Fingerspitzen auf die Mitte von a1 und dann von h8 (a1 links vorn aus Sicht des Arms, +Y; die Software legt a1 anders als `cad/python/kin.py`)

## 7. Figurenmaße eintragen

- [ ] Eigenen Satz nachmessen und in `PIECE_DIMS` in `src/games/chess/board.py` eintragen: `height` (Gesamthöhe), `base_d` (Fußdurchmesser), `grasp_d` (Durchmesser auf Greifhöhe = 15 mm unter der Spitze)
- [ ] Danach neu planen und den Bericht prüfen (Abstände, Abbrüche):
  `python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --export ../web/replay_data.json`

## 8. Offener Punkt: Greifhöhe (am gedruckten Greifer prüfen)

Annahme in der Software: Der Backenträger sitzt **18,4 mm über dem Greifpunkt** (`greifer2.py`: `GRIP_X − X_FB[0] = 4 + 0,45 · 32`, in `ArmGeometry.housing_above_grip`). Gegriffen wird **15 mm unter der Figurspitze** (`GRASP_BELOW_TOP` in `board.py`). Zwischen Spitze und Backenträger bleiben also 3,4 mm Luft.

- [ ] Am gedruckten Greifer messen: Abstand Unterkante Backenträger bis Greifpunkt (Mitte der Fingerkontaktfläche). Ergebnis: ______ mm
- [ ] Höchste Figur (König) mit geschlossenem Greifer 15 mm unter der Spitze greifen: Stößt die Spitze oben an? Rutscht die Figur?
- [ ] Bauer (50 mm) genauso greifen: Fingerspitzen frei vom Brett?
- [ ] Weicht das Maß ab, `housing_above_grip` (`src/arm/config.py`) bzw. `GRASP_BELOW_TOP` anpassen und neu planen

## 9. Erste Fahrt am Arm

Erst wenn 1–8 erledigt sind:

- [ ] Startaufstellung, Reservedamen in der Ablage (wie in der Animation)
- [ ] `python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --run --port PORT --step --speed 0.5 --plies 3`
- [ ] Software-Halt greift bei Strg+C, Schleppfehler > 8°, Doppelantrieb uneinig > 3°, > 65 °C, Last > 85 %, Spannung außerhalb des Fensters, Fehlerbit, Schienenstrom > 4,5 A länger als 0,6 s. Das ersetzt keinen Not-Aus.
- [ ] **Greifkontrolle einmessen:** In der App eine Figur greifen (Status → Greifkontrolle zeigt Öffnung und Last). Dann ohne Figur greifen. Die Schwellen `grip_min_gap_mm` (0,4 mm) und `grip_min_load_pct` (10 %) in `arm/hardware.py` so setzen, dass beides sicher unterschieden wird.

## 10. Kamera und Zugerkennung (nur lesend, bis auf die Scanposen)

- [ ] Druckvorlagen: `python -m vision.markers`, 100 % drucken, Kontrollbalken nachmessen
- [ ] Sechs Brettmarker aufkleben (Lage auf dem Blatt und in [Fernsteuerung](Fernsteuerung.md#bilderkennung-brett-zug-des-menschen))
- [ ] Kamera kalibrieren: `python -m vision.calibrate --camera 0` (Fehler < 0,5 px, Bildwinkel notieren: ____°)
- [ ] App, Drehmoment aus, Arm von Hand über das Brett halten: Kamerablick zeigt das Brett gerade und vollständig
- [ ] Mit Drehmoment: „Partie gegen den Roboter starten“, einen Zug machen, „Ich habe gezogen“ – wird der Zug richtig erkannt?

## Weitere offene Punkte (aus der Software-Anleitung)

- [x] STS3032 (5 V) und STS3215 (12 V) gemeinsam an einem Bus: getrennte Versorgung, gemeinsame Masse und Signal; die Software prüft die Spannung je Servotyp (siehe Schritt 0)
- [ ] Hüllradien in `ArmGeometry`, Tempogrenzen in `config.py` (180°/s am Servo) am Arm bestätigen
