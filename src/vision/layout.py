"""Lage der sechs ArUco-Marker am Brett (Armkoordinaten, mm).

Die Marker liegen seitlich neben dem Brett, im Streifen zwischen Brettkante (|y| = 220) und der
Ablage fuer geschlagene Figuren (ab |y| = 253, ``games.chess.board.GRAVE_Y0``), je drei pro Seite
auf Hoehe der Reihengrenzen 2/3, 4/5 und 6/7. Nicht an den Ecken: hohe Figuren kippen im
Weitwinkelbild nach aussen und verdecken dort die Marker (Tuerme a1/h1/a8/h8). Fuer die
Erkennung reichen 2 sichtbare Marker. Oberkante zeigt vom Roboter weg (+X).

  a-Seite (+Y):  ID 0 (Reihe 2/3)   ID 1 (Reihe 4/5)   ID 2 (Reihe 6/7)
  h-Seite (-Y):  ID 3 (Reihe 2/3)   ID 4 (Reihe 4/5)   ID 5 (Reihe 6/7)

Abweichende Lage (anderes Brett, Marker auf dem Tisch) in ``config/vision.json``:
  {"markers": [{"id": 0, "x": 230, "y": 236, "size": 30}, ...], "z": -45}
Masse nach dem Aufkleben mit dem Lineal nachmessen und dort eintragen.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from arm.config import BOARD, REPO_ROOT

VISION_FILE = REPO_ROOT / "config" / "vision.json"
DICTIONARY = "DICT_4X4_50"
MARKER_SIZE = 30.0          # mm Kantenlaenge (schwarzer Rand eingeschlossen)
SIDE_GAP = 1.0              # mm zwischen Brettkante und Marker
RANK_LINES = (2, 4, 6)      # Markermitte auf Hoehe dieser Reihengrenzen (Anzahl Reihen ab Reihe 1)


@dataclass(frozen=True)
class Marker:
    id: int
    x: float
    y: float
    size: float = MARKER_SIZE

    def corners(self) -> list[tuple[float, float]]:
        """Ecken in ArUco-Reihenfolge (oben links, oben rechts, unten rechts, unten links) beim
        Blick von oben mit 'oben' = +X (vom Roboter weg) und 'links' = +Y (a-Seite)."""
        h = self.size / 2
        return [(self.x + h, self.y + h), (self.x + h, self.y - h),
                (self.x - h, self.y - h), (self.x - h, self.y + h)]


def default_markers() -> list[Marker]:
    y = 4 * BOARD.square + SIDE_GAP + MARKER_SIZE / 2
    xs = [BOARD.edge_x + k * BOARD.square for k in RANK_LINES]
    return ([Marker(i, x, +y) for i, x in enumerate(xs)] +
            [Marker(3 + i, x, -y) for i, x in enumerate(xs)])


def load_layout() -> tuple[list[Marker], float]:
    """Marker und Hoehe der Markerebene (Standard: Brettoberflaeche)."""
    if VISION_FILE.exists():
        d = json.loads(VISION_FILE.read_text(encoding="utf-8"))
        ms = [Marker(int(m["id"]), float(m["x"]), float(m["y"]), float(m.get("size", MARKER_SIZE)))
              for m in d.get("markers", [])]
        return (ms or default_markers()), float(d.get("z", BOARD.z))
    return default_markers(), BOARD.z


def square_center(file: int, rank: int) -> tuple[float, float]:
    """Nominelle Feldmitte (wie games.chess.board._nominal)."""
    return BOARD.edge_x + (rank + 0.5) * BOARD.square, (3.5 - file) * BOARD.square
