"""Brett-Scan aus zwei Aufnahmen und Vergleich zweier Scans.

Die Hand verdeckt in jeder Aufnahme einen Keil zum Roboter hin (Greifergehaeuse und Finger unter
der Kamera, beim 130-Grad-Objektiv etwa das untere Bilddrittel). Deshalb zwei Posen ueber dem
Brett: ``hinten`` sieht Reihe 2-8, ``vorne`` Reihe 1-7. Je Feld zaehlt die Aufnahme, in der es frei
liegt. Finger in der Scanpose quer (90 Grad) und geschlossen: dann liegen beide hinter der
Werkzeugachse und ragen am wenigsten ins Bild.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from arm.config import BOARD, GEOM

from .board import INNER, TOP_PX_PER_MM, BoardVision, Detection
from .geometry import hand_mask

# (Name, Greifpunkt) der Scanposen; Greifer senkrecht, Finger quer und geschlossen
SCAN_VIEWS = (("hinten", (320.0, 0.0, BOARD.z + 320.0)), ("vorne", (200.0, 0.0, BOARD.z + 320.0)))
SCAN_CLOSE_ANGLE = math.pi / 2
SCAN_HALF_OPEN = GEOM.grip_half_min
VISIBLE_MIN = 0.9          # Anteil eines Feldes, der frei sein muss


class VisionError(RuntimeError):
    pass


@dataclass
class View:
    name: str
    top: np.ndarray            # Draufsicht (BGR)
    valid: np.ndarray          # Draufsicht-Maske: 255 = im Bild und nicht von der Hand verdeckt
    vis: np.ndarray            # [file][rank] sichtbarer Anteil
    det: Detection


@dataclass
class Scan:
    views: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)
    fen: str | None = None     # Brettstand, zu dem der Scan gehoert

    def info(self) -> dict:
        return dict(views={n: dict(markers=v.det.ids, rms_mm=round(v.det.rms_mm, 2),
                                   visible=int((v.vis >= VISIBLE_MIN).sum())) for n, v in self.views.items()},
                    ts=self.ts, fen=self.fen)


def make_view(bv: BoardVision, name: str, img: np.ndarray, q, half_open: float) -> View:
    import cv2
    und = bv.undistort(img)
    det = bv.detect(und, undistorted=True)
    if det is None:
        raise VisionError(f"Aufnahme {name}: zu wenige Marker sichtbar (mind. 2 von {len(bv.markers)}) - "
                          "Licht, Marker verdeckt oder verrutscht?")
    h, w = und.shape[:2]
    K = None
    if bv.intr is not None:
        K = cv2.getOptimalNewCameraMatrix(*_scaled_K(bv, w, h), (w, h), 0.0)[0]
    valid = np.full((h, w), 255, np.uint8)
    valid[hand_mask(q, half_open, (w, h), K) > 0] = 0
    T = bv.M_top @ det.H
    top = cv2.warpPerspective(und, T, bv.top_size, borderMode=cv2.BORDER_CONSTANT, borderValue=(40, 40, 40))
    vtop = cv2.warpPerspective(valid, T, bv.top_size, flags=cv2.INTER_NEAREST)
    vis = np.zeros((8, 8))
    half = INNER * BOARD.square * TOP_PX_PER_MM / 2
    for f in range(8):
        for r in range(8):
            cx, cy = bv.square_px(f, r)
            patch = vtop[int(cy - half):int(cy + half), int(cx - half):int(cx + half)]
            vis[f, r] = float((patch > 0).mean()) if patch.size else 0.0
    return View(name, top, vtop, vis, det)


def _scaled_K(bv: BoardVision, w: int, h: int):
    K = bv.intr["K"].copy()
    cw, ch = bv.intr["size"]
    if (cw, ch) != (w, h):
        K[0] *= w / cw
        K[1] *= h / ch
    return K, bv.intr["dist"]


def compare(bv: BoardVision, ref: Scan, cur: Scan) -> tuple[np.ndarray, np.ndarray]:
    """Aenderung je Feld [file][rank] und Sichtbarkeit (0 = in keiner Aufnahme frei)."""
    change = np.zeros((8, 8))
    best = np.zeros((8, 8))
    for name, v in cur.views.items():
        r = ref.views.get(name)
        if r is None:
            continue
        c = bv.square_change(r.top, v.top)
        both = np.minimum(r.vis, v.vis)
        take = both > best
        change[take] = c[take]
        best = np.maximum(best, both)
    change[best < VISIBLE_MIN] = 0.0
    return change, best


def composite(scan: Scan) -> np.ndarray:
    """Eine Draufsicht aus allen Aufnahmen: jedes Pixel aus einer Aufnahme, in der es frei ist."""
    views = list(scan.views.values())
    out = views[0].top.copy()
    filled = views[0].valid > 0
    for v in views[1:]:
        take = (~filled) & (v.valid > 0)
        out[take] = v.top[take]
        filled |= take
    out[~filled] = (out[~filled] * 0.35).astype(out.dtype)
    return out
