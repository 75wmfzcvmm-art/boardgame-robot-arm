# Software: Partie nachspielen

Stand 5.12.2026, Branch `feature/schach-replay`. Die Software spielt eine Schachpartie aus einer PGN-Datei mit dem Arm nach. Getestet mit Carlsen – Nakamura (3|0 Thursday, 3.12.2026): 79 Halbzüge in 17,7 min Fahrzeit. Dabei wird jede Pose im 20-ms-Raster auf Kollisionen geprüft, und es gab keine.

## Kette

1. **PGN einlesen** (python-chess): Züge prüfen, Sonderzüge erkennen
2. **Zugplaner** `src/games/chess/move_planner.py`: Zug → Umsetz-Aktionen, z. B. Opfer in die Ablage, dann eigene Figur
3. **Greifen/Absetzen** `src/arm/pick_place.py`: Greifrichtung, Transporthöhe, Teilstücke
4. **IK + Bahn** `src/arm/kinematics.py`, `src/arm/trajectory.py`: Gelenkwinkel alle 20 ms, Minimum-Jerk, Tempogrenzen
5. **Kollisionsprüfung** `src/arm/collision.py`: jede Pose gegen Brett, Figuren und gehaltene Figur; zu knapp → Stufe 3 plant 20 mm höher neu
6. **Servos** `src/arm/hardware.py`, `src/arm/servo_bus.py`: Ticks, Sync-Write mit 50 Hz, Überwachung

## Installation

```bash
git checkout feature/schach-replay
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -e .[dev]
pytest                                               # 27 Tests, ~30 s
```

## Simulieren und ausführen

```bash
cd src
python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --export ../web/replay_data.json
cd ../web && python -m http.server 8000             # http://localhost:8000/replay.html
cd ../src
python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --run --port COM3 --step --speed 0.5
```

Die Planung dauert ca. 2 min und wird in `build/` zwischengespeichert. Ein Zug, den der Planer nicht sicher fahren kann, bricht mit einer Meldung ab.

## Inbetriebnahme

| Servo | Gelenk | Typ | Untersetzung |
| --- | --- | --- | --- |
| 1 | Basis | STS3215 12 V | 1:1 |
| 2, 3 | Schulter (doppelt) | STS3215 12 V | 1:3 |
| 4, 5 | Ellbogen (doppelt) | STS3215 12 V | 1:1,5 |
| 6 | Unterarm drehen (bleibt 0) | STS3215 12 V | 1:1 |
| 7 | Nicken | STS3032 5 V | 1:1 |
| 8 | Rollen | STS3032 5 V | 1:1 |
| 9 | Greifer, Ritzel m1 z24 | STS3032 5 V | 34 Ticks/mm |

1. `python -m arm.calibrate set-id 1 7 --port COM3`: IDs vergeben, immer nur ein Servo am Bus
2. `python -m arm.calibrate scan`: alle IDs 1–9 da? Spannungen plausibel?
3. `python -m arm.calibrate direction`: jeden Servo 10° bewegen, Richtung bestätigen (Arm abstützen)
4. `python -m arm.calibrate zero`: Kalibrierpose = Basis 0°, Oberarm senkrecht (90°), Unterarm waagrecht vor (−90°), Greifer senkrecht nach unten (Nicken −90°), Finger quer zum Arm, Greifer zu. Das Programm prüft, ob jeder Gelenkbereich in 0–4095 Ticks passt.
5. `python -m arm.calibrate show`: Greifpunkt live, mit dem Lineal gegenprüfen (Ziel ±3 mm)
6. `python -m arm.calibrate board`: Fingerspitzen auf a1 und h8, daraus Lage und Drehung des Bretts
7. Figurenmaße des eigenen Satzes in `PIECE_DIMS` (`src/games/chess/board.py`) eintragen

Ergebnisse stehen in `config/servo_calibration.json` und `config/board_calibration.json`.

## Sicherheit

- Software-Halt bei Strg+C, Schleppfehler > 8°, Doppelantrieb uneinig > 3°, > 65 °C, Last > 85 %. Ein Software-Halt ersetzt keinen Not-Aus: Hand am Schalter.
- Basis festschrauben; erste Läufe mit `--speed 0.5 --step`.
- Doppelantriebe bekommen ihre Ziele immer im selben Paket.

## Annahmen, die am Arm zu prüfen sind

- **Greifhöhe:** Backenträger 18,4 mm über dem Greifpunkt (`greifer2.py`, `X_FB`), daher Griff 15 mm unter der Figurspitze. Mit `pick = 25 mm` aus der CAD-Prüfung stieße jede Figur über 43 mm oben an, also der ganze Satz bis hinunter zum Bauern (50 mm).
- Figurenmaße, Hüllradien in `ArmGeometry`, Tempogrenzen in `config.py` (180°/s am Servo, vorsichtig angesetzt).
- `cad/python/kin.py:target` legt die a-Linie auf −Y (spiegelbildlich). Die Software legt a1 links vorne (+Y), wie aus Sicht von Weiß.
- STS3032 und STS3215 gemeinsam an einem Bus (offener Punkt aus dem Entwicklungsverlauf).
