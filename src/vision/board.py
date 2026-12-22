"""Brett im Kamerabild finden und als Draufsicht entzerren (OpenCV).

Ablauf:
  1. Bild entzerren, falls ``config/camera_calibration.json`` existiert (``python -m vision.calibrate``).
     Die innomaker-Kamera hat ein Weitwinkelobjektiv (~130 Grad diagonal) mit deutlicher
     Tonnenverzeichnung: ohne Kalibrierung werden die Feldraender am Bildrand krumm.
  2. ArUco-Marker (DICT_4X4_50, IDs 0-5, ``layout``) finden, Ecken subpixelgenau.
  3. Homographie Bild -> Brettebene aus allen gefundenen Markerecken (mind. 2 Marker).
  4. Draufsicht: Brett von oben, a-Linie links, Reihe 8 oben (wie die App das Brett zeigt).
  5. Feldaenderung zweier Draufsichten: Helligkeit/Farbe im inneren Teil jedes Feldes.

Die Draufsicht stimmt nur in der Brettebene. Hohe Figuren kippen im Bild vom Bildmittelpunkt weg
und ueberdecken Nachbarfelder; die Zugerkennung (``moves``) beruecksichtigt das, indem sie nur
erlaubte Zuege vergleicht.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np

from arm.config import BOARD, REPO_ROOT

from .layout import DICTIONARY, load_layout, square_center

CAM_CALIB_FILE = REPO_ROOT / "config" / "camera_calibration.json"
TOP_PX_PER_MM = 1.0
TOP_MARGIN = 45.0          # mm um das Brett herum (Marker sichtbar)
INNER = 0.55               # Anteil der Feldbreite, der fuer die Aenderung ausgewertet wird
MIN_MARKERS = 2


def _cv2():
    import cv2
    return cv2


@dataclass
class Detection:
    H: np.ndarray              # entzerrtes Bild (px) -> Brettebene (mm, Armkoordinaten X/Y)
    ids: list[int]             # gefundene Marker
    rms_mm: float              # Rueckprojektionsfehler der Markerecken
    size: tuple[int, int]      # Bildgroesse (Breite, Hoehe)
    corners_px: dict           # id -> 4x2 Pixel (entzerrt)

    def to_json(self) -> dict:
        return dict(ids=self.ids, rms_mm=round(self.rms_mm, 2), size=list(self.size))


def load_intrinsics(path=CAM_CALIB_FILE) -> dict | None:
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    return dict(K=np.array(d["K"], dtype=float), dist=np.array(d["dist"], dtype=float),
                size=tuple(d["size"]), rms=d.get("rms"))


class BoardVision:
    def __init__(self, intrinsics: dict | None | str = "auto", layout=None):
        cv2 = _cv2()
        self.intr = load_intrinsics() if intrinsics == "auto" else intrinsics
        self.markers, self.plane_z = layout or load_layout()
        self.by_id = {m.id: m for m in self.markers}
        dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, DICTIONARY))
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        params.adaptiveThreshWinSizeMax = 53
        self.detector = cv2.aruco.ArucoDetector(dic, params)
        self._maps: dict = {}
        span = 8 * BOARD.square + 2 * TOP_MARGIN
        self.top_size = (int(round(span * TOP_PX_PER_MM)),) * 2
        s = TOP_PX_PER_MM
        self.y_max = 4 * BOARD.square + TOP_MARGIN
        self.x_max = BOARD.edge_x + 8 * BOARD.square + TOP_MARGIN
        # Brett (X, Y) -> Draufsicht (Spalte, Zeile): a-Linie (+Y) links, Reihe 8 (+X) oben
        self.M_top = np.array([[0.0, -s, s * self.y_max], [-s, 0.0, s * self.x_max], [0.0, 0.0, 1.0]])

    # ---------------------------------------------------------------- Entzerren
    def undistort(self, img: np.ndarray) -> np.ndarray:
        if not self.intr:
            return img
        cv2 = _cv2()
        h, w = img.shape[:2]
        if (w, h) not in self._maps:
            K = self.intr["K"].copy()
            cw, ch = self.intr["size"]
            if (cw, ch) != (w, h):                # anderes Bildformat: Brennweite mitskalieren
                K[0] *= w / cw
                K[1] *= h / ch
            newK, _ = cv2.getOptimalNewCameraMatrix(K, self.intr["dist"], (w, h), 0.0)
            self._maps[(w, h)] = cv2.initUndistortRectifyMap(K, self.intr["dist"], None, newK, (w, h),
                                                              cv2.CV_16SC2)
        m1, m2 = self._maps[(w, h)]
        return cv2.remap(img, m1, m2, cv2.INTER_LINEAR)

    # ---------------------------------------------------------------- Marker
    def detect(self, img: np.ndarray, undistorted: bool = False) -> Detection | None:
        cv2 = _cv2()
        und = img if undistorted else self.undistort(img)
        gray = cv2.cvtColor(und, cv2.COLOR_BGR2GRAY) if und.ndim == 3 else und
        corners, ids, _ = self.detector.detectMarkers(gray)
        if ids is None:
            return None
        src, dst, found = [], [], {}
        for c, i in zip(corners, ids.flatten()):
            m = self.by_id.get(int(i))
            if m is None or int(i) in found:
                continue
            found[int(i)] = c.reshape(4, 2)
            src.extend(c.reshape(4, 2))
            dst.extend(m.corners())
        if len(found) < MIN_MARKERS:
            return None
        src, dst = np.array(src, dtype=np.float64), np.array(dst, dtype=np.float64)
        H, _ = cv2.findHomography(src, dst, 0)
        if H is None:
            return None
        proj = cv2.perspectiveTransform(src.reshape(-1, 1, 2), H).reshape(-1, 2)
        rms = float(np.sqrt(np.mean(np.sum((proj - dst) ** 2, axis=1))))
        return Detection(H, sorted(found), rms, (gray.shape[1], gray.shape[0]), found)

    # ---------------------------------------------------------------- Draufsicht
    def topview(self, img: np.ndarray) -> tuple[np.ndarray | None, Detection | None]:
        cv2 = _cv2()
        und = self.undistort(img)
        det = self.detect(und, undistorted=True)
        if det is None:
            return None, None
        top = cv2.warpPerspective(und, self.M_top @ det.H, self.top_size, flags=cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT, borderValue=(40, 40, 40))
        return top, det

    def square_px(self, file: int, rank: int) -> tuple[float, float]:
        x, y = square_center(file, rank)
        s = TOP_PX_PER_MM
        return s * (self.y_max - y), s * (self.x_max - x)

    def _features(self, top: np.ndarray) -> np.ndarray:
        cv2 = _cv2()
        lab = cv2.cvtColor(cv2.GaussianBlur(top, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
        x0 = int(TOP_MARGIN * TOP_PX_PER_MM)
        x1 = self.top_size[0] - x0
        board = lab[x0:x1, x0:x1]
        # Belichtung angleichen (Automatik der Kamera): Helligkeit auf Mittelwert/Streuung des Bretts
        L = board[..., 0]
        lab[..., 0] = (lab[..., 0] - L.mean()) / (L.std() + 1e-3) * 40.0 + 128.0
        return lab

    def square_change(self, top_a: np.ndarray, top_b: np.ndarray) -> np.ndarray:
        """Aenderung je Feld, Feld [file][rank] (0..7), etwa 0 (gleich) bis 60 (Figur weg/neu)."""
        fa, fb = self._features(top_a), self._features(top_b)
        d = np.abs(fa - fb)
        d = d[..., 0] + 0.7 * (d[..., 1] + d[..., 2])
        half = INNER * BOARD.square * TOP_PX_PER_MM / 2
        out = np.zeros((8, 8))
        for f in range(8):
            for r in range(8):
                cx, cy = self.square_px(f, r)
                patch = d[int(cy - half):int(cy + half), int(cx - half):int(cx + half)]
                out[f, r] = float(np.mean(patch)) if patch.size else 0.0
        return out

    def annotate(self, top: np.ndarray, change: np.ndarray | None = None, highlight=(),
                 label: str = "") -> np.ndarray:
        """Draufsicht fuer die App: Feldgitter, Koordinaten, veraenderte Felder farbig."""
        cv2 = _cv2()
        img = top.copy()
        sq = BOARD.square * TOP_PX_PER_MM
        x0 = TOP_MARGIN * TOP_PX_PER_MM
        if change is not None:
            hi = max(20.0, float(change.max()))
            over = img.copy()
            for f in range(8):
                for r in range(8):
                    v = float(change[f, r]) / hi
                    if v < 0.25:
                        continue
                    cx, cy = self.square_px(f, r)
                    cv2.rectangle(over, (int(cx - sq / 2), int(cy - sq / 2)), (int(cx + sq / 2), int(cy + sq / 2)),
                                  (0, int(160 * (1 - v)), 255), -1)
            img = cv2.addWeighted(over, 0.45, img, 0.55, 0)
        for i in range(9):
            p = int(round(x0 + i * sq))
            cv2.line(img, (p, int(x0)), (p, int(x0 + 8 * sq)), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.line(img, (int(x0), p), (int(x0 + 8 * sq), p), (255, 255, 255), 1, cv2.LINE_AA)
        for i in range(8):
            cv2.putText(img, "abcdefgh"[i], (int(x0 + (i + 0.42) * sq), int(x0 + 8 * sq + 18)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
            cv2.putText(img, str(8 - i), (int(x0 - 18), int(x0 + (i + 0.6) * sq)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
        for name in highlight:
            f, r = "abcdefgh".index(name[0]), int(name[1]) - 1
            cx, cy = self.square_px(f, r)
            cv2.rectangle(img, (int(cx - sq / 2) + 2, int(cy - sq / 2) + 2),
                          (int(cx + sq / 2) - 2, int(cy + sq / 2) - 2), (80, 220, 80), 3, cv2.LINE_AA)
        if label:
            cv2.putText(img, label, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        return img


def frame_difference(a: np.ndarray, b: np.ndarray) -> float:
    """Mittlere Grauwertaenderung zweier Bilder (Bewegung im Bild, z. B. Hand ueber dem Brett)."""
    cv2 = _cv2()
    ga = cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (160, 90)).astype(np.float32)
    gb = cv2.resize(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), (160, 90)).astype(np.float32)
    return float(np.mean(np.abs(ga - gb)))


def encode_jpeg(img: np.ndarray, quality: int = 85) -> bytes:
    cv2 = _cv2()
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("JPEG-Kodierung fehlgeschlagen")
    return buf.tobytes()
