"""Schachbrett-Geometrie: Felder, Figurenmasse, Ablage fuer geschlagene Figuren.

Brett in Turniergroesse (Feld 55 mm, Koenig 95 mm). Der Arm steht hinter Reihe 1 (Weiss)
und schaut in +X. +Y ist damit (von hinten gesehen) links: Dort liegt wie beim Weiss-Spieler
die a-Linie, rechts (-Y) die h-Linie, a1 ist ein dunkles Feld links vorne.
Hinweis: cad/python/kin.py:target legt die a-Linie auf -Y (spiegelbildlich). Fuer die
Kollisionspruefung im CAD ist das egal, fuer das echte Spiel gilt die Zuordnung hier.

Nach ``python -m arm.calibrate board`` wird die eingelernte Brettlage (a1, h8) verwendet.
"""
from __future__ import annotations

import json
import math

import chess

from arm.config import BOARD, REPO_ROOT
from arm.kinematics import Unreachable, inverse
from arm.pick_place import Item

# Staunton-Turniersatz, Koenig 95 mm. Typische Masse; mit dem eigenen Satz nachmessen.
#   height  Hoehe, base_d Fussdurchmesser (Huellzylinder fuer die Kollisionspruefung)
#   grasp_d Durchmesser an der Greifstelle (Kopf/Krone)
# Gegriffen wird GRASP_BELOW_TOP unter der Spitze: Das Greifergehaeuse beginnt 18,4 mm ueber dem
# Greifpunkt (greifer2.py: X_FB[0]), tiefer gegriffene Figuren wuerden oben anstossen.
GRASP_BELOW_TOP = 15.0
PIECE_DIMS = {
    chess.KING:   dict(height=95.0, base_d=44.0, grasp_d=27.0),
    chess.QUEEN:  dict(height=85.0, base_d=41.0, grasp_d=26.0),
    chess.BISHOP: dict(height=72.0, base_d=37.0, grasp_d=21.0),
    chess.KNIGHT: dict(height=62.0, base_d=37.0, grasp_d=20.0),
    chess.ROOK:   dict(height=55.0, base_d=37.0, grasp_d=30.0),
    chess.PAWN:   dict(height=50.0, base_d=31.0, grasp_d=21.0),
}
# Springerkopf ist laenglich (Blickrichtung entlang der Linie) -> quer dazu greifen,
# also Finger in Y schliessen (Weltwinkel 90 Grad +- 30 Grad).
KNIGHT_CLOSE_DIRS = (60.0, 75.0, 90.0, 105.0, 120.0)


BOARD_CALIB_FILE = REPO_ROOT / "config" / "board_calibration.json"


def _nominal(f: float, r: float) -> tuple[float, float]:
    return BOARD.edge_x + (r + 0.5) * BOARD.square, (3.5 - f) * BOARD.square


def _load_board_transform():
    """Aus eingelernten a1/h8 eine Verschiebung + Drehung berechnen (Brett liegt nie exakt)."""
    if not BOARD_CALIB_FILE.exists():
        return None
    m = json.loads(BOARD_CALIB_FILE.read_text())
    (ax, ay), (hx, hy) = _nominal(0, 0), _nominal(7, 7)
    (mx1, my1), (mx2, my2) = m["a1"][:2], m["h8"][:2]
    rot = math.atan2(my2 - my1, mx2 - mx1) - math.atan2(hy - ay, hx - ax)
    c, s = math.cos(rot), math.sin(rot)
    cx, cy = (ax + hx) / 2, (ay + hy) / 2
    mcx, mcy = (mx1 + mx2) / 2, (my1 + my2) / 2
    return lambda x, y: (mcx + c * (x - cx) - s * (y - cy), mcy + s * (x - cx) + c * (y - cy))


_BOARD_T = _load_board_transform()


def square_xy(sq: int) -> tuple[float, float]:
    """Feldmitte in Armkoordinaten (mm)."""
    x, y = _nominal(chess.square_file(sq), chess.square_rank(sq))
    return _BOARD_T(x, y) if _BOARD_T else (x, y)


def make_item(item_id: str, piece: chess.Piece, x: float, y: float) -> Item:
    d = PIECE_DIMS[piece.piece_type]
    dirs = KNIGHT_CLOSE_DIRS if piece.piece_type == chess.KNIGHT else None
    return Item(item_id, x, y, d["height"], d["base_d"] / 2, d["height"] - GRASP_BELOW_TOP,
                d["grasp_d"], close_dirs=dirs)


# Ablage: geschlagene schwarze Figuren rechts (-Y, neben der h-Linie), weisse links (+Y).
# Raster 60 mm, nur Plaetze, die der Arm auch mit erhobener Figur sicher erreicht.
GRAVE_PITCH = 60.0
GRAVE_Y0 = 4 * 55.0 + 55.0  # 55 mm Abstand zur Brettkante (Brettrand + Luft)
GRAVE_RMAX = 545.0           # mm radial, Reserve zur Reichweite


def graveyard_slots(color: chess.Color) -> list[tuple[float, float]]:
    side = -1.0 if color == chess.BLACK else 1.0
    slots = []
    for col in range(4):
        y = side * (GRAVE_Y0 + col * GRAVE_PITCH)
        for row in range(8):
            x = BOARD.edge_x + 40.0 + row * GRAVE_PITCH
            if math.hypot(x, y) > GRAVE_RMAX:
                continue
            try:
                inverse(x, y, BOARD.z + 200.0)
            except Unreachable:
                continue
            slots.append((x, y))
    return slots
