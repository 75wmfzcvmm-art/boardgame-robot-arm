"""Kamerakalibrierung mit der ChArUco-Tafel (``python -m vision.markers`` druckt sie).

  python -m vision.calibrate --camera 0                 # live: Tafel 20x in verschiedenen Lagen zeigen
  python -m vision.calibrate --images fotos/*.jpg       # aus vorhandenen Fotos

Schreibt ``config/camera_calibration.json`` (Kameramatrix K, Verzeichnung, Bildgroesse, Fehler).
Ohne diese Datei arbeitet die Bilderkennung mit dem verzerrten Bild; die Marker-Homographie
gleicht das in Brettmitte gut aus, am Rand (Reihe 1/8, a/h) verschieben sich die Felder aber
um einige mm.

Lesend: bewegt keinen Servo. Die Kamera kann dafuer an der Hand bleiben, die Tafel wird von Hand
bewegt: schraeg, nah, fern, in alle Bildecken. Gute Kalibrierung: Fehler < 0.5 px.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import time

import numpy as np

from .board import CAM_CALIB_FILE
from .markers import CHARUCO_SQUARE, CHARUCO_SQUARES, charuco_board

MIN_CORNERS = 12           # Ecken je Bild, sonst verworfen
MIN_IMAGES = 8
RMS_GOOD = 0.5
RMS_BAD = 1.5


class CalibrationError(RuntimeError):
    pass


class Collector:
    """Sammelt ChArUco-Ecken aus Einzelbildern."""

    def __init__(self, square_mm: float = CHARUCO_SQUARE):
        import cv2
        self.board = charuco_board()
        if abs(square_mm - CHARUCO_SQUARE) > 1e-6:     # Tafel anders gross gedruckt
            self.board = cv2.aruco.CharucoBoard(CHARUCO_SQUARES, square_mm,
                                                square_mm * self.board.getMarkerLength() / CHARUCO_SQUARE,
                                                self.board.getDictionary())
        self.detector = cv2.aruco.CharucoDetector(self.board)
        self.obj: list[np.ndarray] = []
        self.img: list[np.ndarray] = []
        self.size: tuple[int, int] | None = None
        self._last_centroid = None

    def add(self, frame: np.ndarray, min_shift_px: float = 0.0) -> int:
        """Bild auswerten; gibt die Zahl der gefundenen Ecken zurueck (0 = verworfen)."""
        import cv2
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        size = (gray.shape[1], gray.shape[0])
        if self.size is not None and size != self.size:
            raise CalibrationError(f"Bildgroesse wechselt ({self.size} -> {size})")
        ch_corners, ch_ids, _, _ = self.detector.detectBoard(gray)
        if ch_ids is None or len(ch_ids) < MIN_CORNERS:
            return 0
        c = ch_corners.reshape(-1, 2).mean(axis=0)
        if min_shift_px and self._last_centroid is not None and np.linalg.norm(c - self._last_centroid) < min_shift_px:
            return 0                                   # fast gleiche Lage wie das letzte Bild
        obj, imgp = self.board.matchImagePoints(ch_corners, ch_ids)
        self.obj.append(obj.astype(np.float32))
        self.img.append(imgp.astype(np.float32))
        self.size = size
        self._last_centroid = c
        return len(ch_ids)

    def coverage(self) -> float:
        """Anteil eines 4x4-Rasters ueber das Bild, in dem Ecken lagen (Rand mitkalibrieren!)."""
        if not self.img:
            return 0.0
        W, H = self.size
        pts = np.concatenate([p.reshape(-1, 2) for p in self.img])
        cells = {(min(3, int(4 * x / W)), min(3, int(4 * y / H))) for x, y in pts}
        return len(cells) / 16

    def calibrate(self) -> dict:
        import cv2
        if len(self.obj) < MIN_IMAGES:
            raise CalibrationError(f"nur {len(self.obj)} brauchbare Bilder, mindestens {MIN_IMAGES}")
        rms, K, dist, _, _ = cv2.calibrateCamera(self.obj, self.img, self.size, None, None)
        W, H = self.size
        hfov = float(np.degrees(2 * np.arctan(W / (2 * K[0, 0]))))
        return dict(K=K.tolist(), dist=dist.ravel().tolist(), size=list(self.size), rms=float(rms),
                    images=len(self.obj), coverage=round(self.coverage(), 2), hfov_deg=round(hfov, 1),
                    date=time.strftime("%Y-%m-%d %H:%M"))


def save(result: dict, path=CAM_CALIB_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")


def verdict(result: dict) -> list[str]:
    out = [f"Fehler {result['rms']:.2f} px aus {result['images']} Bildern, Bildabdeckung "
           f"{100 * result['coverage']:.0f} %, horizontaler Bildwinkel {result['hfov_deg']:.0f} Grad"]
    if result["rms"] > RMS_BAD:
        out.append("ACHTUNG: Fehler gross - Tafel wellig, Bilder verwackelt oder Tafelmass falsch (--square)?")
    elif result["rms"] > RMS_GOOD:
        out.append("Brauchbar; mit mehr schraegen Bildern am Bildrand wird es besser.")
    if result["coverage"] < 0.75:
        out.append("Bildecken kaum abgedeckt: Tafel auch in die Ecken halten (Weitwinkel verzerrt dort am meisten).")
    return out


def _live(col: Collector, camera, frames: int, show: bool):
    import cv2
    from remote.camera import OpenCVCamera
    cam = OpenCVCamera(camera)
    cam.start()
    try:
        print(f"Tafel vor die Kamera halten und langsam bewegen; {frames} Bilder werden gesammelt ...")
        t_end = time.time() + 300
        while len(col.obj) < frames and time.time() < t_end:
            f = cam.frame()
            if f is None:
                time.sleep(0.1)
                continue
            n = col.add(f, min_shift_px=0.04 * f.shape[1])
            if n:
                print(f"  Bild {len(col.obj):2d}/{frames}: {n} Ecken, Abdeckung {100 * col.coverage():.0f} %")
                time.sleep(0.4)
            if show:
                cv2.imshow("Kalibrierung", cv2.resize(f, (960, 540)))
                if cv2.waitKey(1) == 27:
                    break
            time.sleep(0.05)
    finally:
        cam.stop()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--camera", help="Kameraindex oder Geraetepfad (live)")
    src.add_argument("--images", nargs="+", help="Bilddateien (Glob-Muster erlaubt)")
    ap.add_argument("--frames", type=int, default=20, help="Bilder im Live-Modus")
    ap.add_argument("--square", type=float, default=CHARUCO_SQUARE, help="gemessene Feldgroesse der Tafel (mm)")
    ap.add_argument("--show", action="store_true", help="Livebild anzeigen (nicht headless)")
    ap.add_argument("--out", default=str(CAM_CALIB_FILE))
    a = ap.parse_args(argv)
    import cv2  # noqa: F401  (frueh scheitern, wenn opencv fehlt)
    col = Collector(a.square)
    if a.images:
        files = sorted({p for pat in a.images for p in (glob.glob(pat) or [pat])})
        for p in files:
            img = cv2.imread(p)
            if img is None:
                print(f"  {p}: nicht lesbar")
                continue
            n = col.add(img)
            print(f"  {p}: {n or 'keine Tafel / zu wenige'} Ecken")
    else:
        _live(col, int(a.camera) if a.camera.isdigit() else a.camera, a.frames, a.show)
    try:
        res = col.calibrate()
    except CalibrationError as e:
        print(f"Kalibrierung nicht moeglich: {e}")
        return 1
    from pathlib import Path
    save(res, Path(a.out))
    print("\n".join(verdict(res)))
    print(f"gespeichert: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
