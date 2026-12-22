"""Kamerabild fuer die App.

``OpenCVCamera``  echte UVC-Kamera an der Hand (innomaker U20CAM-1080P / Arducam B0468), per OpenCV
``SimCamera``     berechnetes Bild aus der aktuellen Armpose: Brett mit ArUco-Markern, Figuren und
                  Finger so, wie die Handkamera sie ungefaehr saehe (Lochkamera 16:9, Lage und
                  Bildwinkel aus ``arm.config.CAMERA``, ohne Verzeichnung)

Beide liefern JPEG-Bilder: ``latest()`` fuer den Livestrom (verkleinert), ``snapshot()`` in voller
Aufloesung, und ``frame()`` als BGR-Array fuer die Bildauswertung. Kodiert wird nur, solange
jemand zuschaut (``active``).
"""
from __future__ import annotations

import io
import math
import sys
import threading
import time

import numpy as np

_MARKER_BITS: dict = {}


def _marker_bits(mid: int):
    """6x6-Raster (mit schwarzem Rand) eines ArUco-Markers, None ohne OpenCV."""
    if mid not in _MARKER_BITS:
        try:
            import cv2

            from vision.layout import DICTIONARY
            dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, DICTIONARY))
            _MARKER_BITS[mid] = cv2.aruco.generateImageMarker(dic, mid, 6) > 127
        except Exception:
            _MARKER_BITS[mid] = None
    return _MARKER_BITS[mid]


class _Base:
    def __init__(self, fps: float = 10.0, stream_width: int = 960, quality: int = 70):
        self.fps = fps
        self.stream_width = stream_width
        self.quality = quality
        self.active = False
        self.error: str | None = None
        self._seq = 0
        self._jpeg = b""
        self._ts = 0.0
        self._lock = threading.Lock()
        self._run = False
        self._thread: threading.Thread | None = None

    def start(self):
        self._run = True
        self._thread = threading.Thread(target=self._loop, name=type(self).__name__, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._run = False
        if self._thread:
            self._thread.join(timeout=3)

    def latest(self) -> tuple[int, bytes, float]:
        with self._lock:
            return self._seq, self._jpeg, self._ts

    def _publish(self, jpeg: bytes):
        with self._lock:
            self._seq += 1
            self._jpeg = jpeg
            self._ts = time.time()

    def info(self) -> dict:
        return dict(kind=type(self).__name__, fps=self.fps, error=self.error)


def _pil_jpeg(img, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def placeholder_jpeg(text: str, size=(640, 480)) -> bytes:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, (24, 26, 30))
    d = ImageDraw.Draw(img)
    d.text((size[0] // 2, size[1] // 2), text, fill=(220, 220, 220), anchor="mm", font=_font(20))
    return _pil_jpeg(img, 80)


_FONTS: dict = {}


def _font(size: int):
    from PIL import ImageFont
    if size not in _FONTS:
        try:
            _FONTS[size] = ImageFont.load_default(size=size)
        except TypeError:                     # Pillow < 10.1
            _FONTS[size] = ImageFont.load_default()
    return _FONTS[size]


# ==================================================================== echte Kamera
class OpenCVCamera(_Base):
    def __init__(self, index: int | str = 0, width: int = 1920, height: int = 1080, **kw):
        super().__init__(**kw)
        self.index = index
        self.size = (width, height)
        self._frame = None
        self._frame_lock = threading.Lock()

    def _open(self):
        import cv2
        if isinstance(self.index, int) or str(self.index).isdigit():
            api = {"win32": cv2.CAP_DSHOW, "darwin": cv2.CAP_AVFOUNDATION}.get(sys.platform, cv2.CAP_V4L2)
            cap = cv2.VideoCapture(int(self.index), api)
        else:
            cap = cv2.VideoCapture(str(self.index))
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # UVC: 1080p nur mit MJPG fluessig
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _loop(self):
        import cv2
        cap = None
        last_enc = 0.0
        while self._run:
            if cap is None or not cap.isOpened():
                cap = self._open()
                if not cap.isOpened():
                    self.error = f"Kamera {self.index} laesst sich nicht oeffnen"
                    self._publish(placeholder_jpeg(self.error))
                    time.sleep(2.0)
                    cap = None
                    continue
                self.error = None
            ok, frame = cap.read()                 # liest immer, damit der Puffer frisch bleibt
            if not ok:
                self.error = "Kamera liefert keine Bilder"
                cap.release()
                cap = None
                time.sleep(0.5)
                continue
            with self._frame_lock:
                self._frame = frame
            now = time.monotonic()
            if self.active and now - last_enc >= 1.0 / self.fps:
                last_enc = now
                h, w = frame.shape[:2]
                if w > self.stream_width:
                    frame = cv2.resize(frame, (self.stream_width, int(h * self.stream_width / w)),
                                       interpolation=cv2.INTER_AREA)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
                if ok:
                    self._publish(buf.tobytes())
        if cap is not None:
            cap.release()

    def frame(self):
        """Letztes Vollbild (BGR) oder None."""
        with self._frame_lock:
            return None if self._frame is None else self._frame.copy()

    def snapshot(self) -> bytes:
        import cv2
        frame = self.frame()
        if frame is None:
            return placeholder_jpeg(self.error or "noch kein Bild")
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return buf.tobytes() if ok else placeholder_jpeg("JPEG-Fehler")

    def info(self):
        return dict(super().info(), index=str(self.index), size=list(self.size))


# ==================================================================== Simulation
class SimCamera(_Base):
    """Rendert die Sicht der Handkamera aus ``state_fn() -> (q, half_open, items)``."""

    def __init__(self, state_fn, size=(960, 540), **kw):
        kw.setdefault("stream_width", size[0])
        super().__init__(**kw)
        self.state_fn = state_fn
        self.size = size

    def _loop(self):
        while self._run:
            t0 = time.monotonic()
            if self.active:
                try:
                    self._publish(_pil_jpeg(self.render(), self.quality))
                    self.error = None
                except Exception as e:  # Darstellung darf den Server nicht stoppen
                    self.error = f"Simulation: {e!r}"
            time.sleep(max(0.0, 1.0 / self.fps - (time.monotonic() - t0)))

    def snapshot(self) -> bytes:
        return _pil_jpeg(self.render(scale=2), 92)

    def frame(self):
        """Vollbild 1920 x 1080 (BGR) wie die echte Kamera."""
        return np.asarray(self.render(scale=2))[:, :, ::-1].copy()

    # ---------------------------------------------------------------- Rendern
    def render(self, scale: int = 1):
        from PIL import Image, ImageDraw

        from arm.config import BOARD, GEOM
        from arm.kinematics import forward
        q, half, items = self.state_fn()
        W, H = self.size[0] * scale, self.size[1] * scale
        img = Image.new("RGB", (W, H), (58, 62, 68))
        d = ImageDraw.Draw(img)
        try:
            fr = forward(q)
        except Exception:
            d.text((W // 2, H // 2), "Pose unbekannt", fill="white", anchor="mm", font=_font(18 * scale))
            return img
        from vision.geometry import camera_frame, focal_px
        tool = fr.tool_dir / np.linalg.norm(fr.tool_dir)
        C, f, right, down, _ = camera_frame(q)       # eine Quelle mit der Bildauswertung
        foc = focal_px(W)

        def proj(P):
            v = np.asarray(P, dtype=float) - C
            z = float(v @ f)
            if z < 15.0:
                return None
            return (W / 2 + foc * float(v @ right) / z, H / 2 + foc * float(v @ down) / z, z)

        def poly(pts3, **kw):
            pp = [proj(p) for p in pts3]
            if all(pp):
                d.polygon([(p[0], p[1]) for p in pp], **kw)

        bz = BOARD.z
        sq = BOARD.square
        x0, y0 = BOARD.edge_x, 4 * sq
        m = 36.0                          # Brettrand (Marker liegen darauf)
        poly([(x0 - m, y0 + m, bz), (x0 + 8 * sq + m, y0 + m, bz), (x0 + 8 * sq + m, -y0 - m, bz),
              (x0 - m, -y0 - m, bz)], fill=(92, 60, 36))
        self._draw_markers(poly, bz)
        for r in range(8):
            for c in range(8):           # Datei c: a = +Y (links aus Sicht des Arms)
                xa, xb = x0 + r * sq, x0 + (r + 1) * sq
                ya, yb = (4 - c) * sq, (3 - c) * sq
                dark = (r + c) % 2 == 0
                poly([(xa, ya, bz), (xb, ya, bz), (xb, yb, bz), (xa, yb, bz)],
                     fill=(167, 121, 79) if dark else (234, 217, 181))
        # Koordinaten am Rand
        for i in range(8):
            for P, txt in (((x0 - 12, (3.5 - i) * sq, bz), "abcdefgh"[i]),
                           ((x0 + (i + 0.5) * sq, y0 + 8, bz), str(i + 1))):
                p = proj(P)
                if p:
                    d.text((p[0], p[1]), txt, fill=(240, 230, 210), anchor="mm", font=_font(11 * scale))

        # Figuren: von hinten nach vorne
        drawn = []
        for it in items:
            base = np.array([it["x"], it["y"], it["z0"]])
            top = base + [0, 0, it["h"]]
            pb, pt = proj(base), proj(top)
            if not pb or not pt:
                continue
            drawn.append((pt[2], it, pb, pt))
        for _, it, pb, pt in sorted(drawn, key=lambda e: -e[0]):
            rb = foc * it["r"] / pb[2]
            rt = foc * it["r"] * 0.7 / pt[2]
            fill, line = ((242, 239, 230), (40, 40, 40)) if it["white"] else ((38, 38, 40), (215, 215, 215))
            d.ellipse([pb[0] - rb, pb[1] - rb, pb[0] + rb, pb[1] + rb], fill=fill, outline=line)
            dx, dy = pt[0] - pb[0], pt[1] - pb[1]
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            d.polygon([(pb[0] + nx * rb * 0.8, pb[1] + ny * rb * 0.8), (pt[0] + nx * rt, pt[1] + ny * rt),
                       (pt[0] - nx * rt, pt[1] - ny * rt), (pb[0] - nx * rb * 0.8, pb[1] - ny * rb * 0.8)],
                      fill=fill, outline=line)
            d.ellipse([pt[0] - rt, pt[1] - rt, pt[0] + rt, pt[1] + rt], fill=fill, outline=line, width=scale)
            d.text((pt[0], pt[1]), it["type"].upper(), fill=line, anchor="mm",
                   font=_font(max(9, int(rt * 1.1))))

        # Greifergehaeuse und Finger (vorne, ueber allem; gleiche Geometrie wie die Handmaske)
        from vision.geometry import hand_polygons
        for poly_px in hand_polygons(q, half, (W, H)):
            d.polygon([tuple(p) for p in poly_px], fill=(74, 78, 86))
        g = fr.grip
        for pos, txt, col, size, anchor in (
                ((W - 10 * scale, H - 10 * scale), "SIMULATION", (255, 196, 64), 13, "rs"),
                ((10 * scale, H - 10 * scale), f"Greifpunkt {g[0]:.0f} / {g[1]:.0f} / {g[2]:.0f} mm",
                 (230, 230, 230), 12, "ls")):
            box = d.textbbox(pos, txt, font=_font(size * scale), anchor=anchor)
            d.rectangle([box[0] - 4 * scale, box[1] - 3 * scale, box[2] + 4 * scale, box[3] + 3 * scale],
                        fill=(20, 22, 26))
            d.text(pos, txt, fill=col, anchor=anchor, font=_font(size * scale))
        return img

    @staticmethod
    def _draw_markers(poly, bz):
        try:
            from vision.layout import load_layout
            markers, _ = load_layout()
        except Exception:
            return
        for mk in markers:
            bits = _marker_bits(mk.id)
            if bits is None:
                return
            h, cell = mk.size / 2, mk.size / 6
            q = h + 2.5                                      # weisser Rand (Aufkleber)
            poly([(mk.x + q, mk.y + q, bz), (mk.x + q, mk.y - q, bz), (mk.x - q, mk.y - q, bz),
                  (mk.x - q, mk.y + q, bz)], fill=(245, 245, 245))
            for i in range(6):                               # Zeile: oben (+X) nach unten
                for j in range(6):                           # Spalte: links (+Y) nach rechts
                    if bits[i, j]:
                        continue
                    xa, ya = mk.x + h - i * cell, mk.y + h - j * cell
                    poly([(xa, ya, bz), (xa, ya - cell, bz), (xa - cell, ya - cell, bz), (xa - cell, ya, bz)],
                         fill=(12, 12, 12))
