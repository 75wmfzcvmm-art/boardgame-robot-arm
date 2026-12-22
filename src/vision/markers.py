"""Druckvorlagen: Brettmarker und ChArUco-Kalibriertafel (A4, 300 dpi).

  python -m vision.markers                 # schreibt docs/druck/brettmarker.pdf + .png
                                           #        und docs/druck/kalibriertafel.pdf + .png

Drucken mit "Tatsaechliche Groesse" / 100 % (nicht "An Seite anpassen"), danach mit dem Lineal
pruefen: der Kontrollbalken muss genau 100 mm lang sein, jeder Marker genau 30 mm (schwarzer Rand).
Weicht es ab, das Mass in ``config/vision.json`` eintragen (``size``) bzw. beim Kalibrieren
``--square`` angeben.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from arm.config import REPO_ROOT

from .layout import DICTIONARY, MARKER_SIZE, default_markers

DPI = 300
A4 = (210.0, 297.0)                        # mm hochkant
OUT_DIR = REPO_ROOT / "docs" / "druck"

# Kalibriertafel: eigenes Woerterbuch, damit sie nie mit den Brettmarkern (4x4, IDs 0-5) verwechselt wird
CHARUCO_DICT = "DICT_5X5_100"
CHARUCO_SQUARES = (9, 6)                   # Felder quer x hoch (Querformat)
CHARUCO_SQUARE = 25.0                      # mm
CHARUCO_MARKER = 18.0                      # mm


def mm(v: float) -> int:
    return int(round(v * DPI / 25.4))


def _font(size_mm: float):
    from PIL import ImageFont
    for name in ("DejaVuSans.ttf", "Arial.ttf", "Helvetica.ttc"):
        try:
            return ImageFont.truetype(name, mm(size_mm))
        except OSError:
            pass
    return ImageFont.load_default()


def charuco_board():
    import cv2
    dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, CHARUCO_DICT))
    return cv2.aruco.CharucoBoard(CHARUCO_SQUARES, CHARUCO_SQUARE, CHARUCO_MARKER, dic)


def marker_image(marker_id: int, size_px: int) -> np.ndarray:
    import cv2
    dic = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, DICTIONARY))
    return cv2.aruco.generateImageMarker(dic, marker_id, size_px, borderBits=1)


def _ruler(d, x0: float, y0: float):
    """100-mm-Kontrollbalken mit cm-Strichen."""
    d.rectangle([mm(x0), mm(y0), mm(x0 + 100), mm(y0 + 2)], fill=0)
    for k in range(11):
        d.line([mm(x0 + 10 * k), mm(y0 - 2), mm(x0 + 10 * k), mm(y0 + 4)], fill=0, width=mm(0.3))
    d.text((mm(x0 + 102), mm(y0 - 1.5)), "100 mm", fill=0, font=_font(3.5))


def marker_sheet():
    """Sechs Brettmarker 30 mm mit Schnittlinien, Pfeil 'vom Roboter weg' und Lagebeschreibung."""
    from PIL import Image, ImageDraw
    W, H = mm(A4[0]), mm(A4[1])
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    d.text((mm(15), mm(12)), "Brettmarker (ArUco 4x4, 30 mm)", fill=0, font=_font(6))
    d.text((mm(15), mm(21)), "Ausschneiden an der gestrichelten Linie. Pfeil zeigt vom Roboter weg.",
           fill=0, font=_font(3.5))
    _ruler(d, 15, 30)
    where = {0: "a-Seite, Hoehe Reihe 2/3", 1: "a-Seite, Hoehe Reihe 4/5", 2: "a-Seite, Hoehe Reihe 6/7",
             3: "h-Seite, Hoehe Reihe 2/3", 4: "h-Seite, Hoehe Reihe 4/5", 5: "h-Seite, Hoehe Reihe 6/7"}
    cell_w, cell_h = 90.0, 72.0
    for k, m in enumerate(default_markers()):
        col, row = k // 3, k % 3
        x0, y0 = 15 + col * (cell_w + 0), 45 + row * cell_h
        # Schnittrahmen (gestrichelt) mit 3 mm weissem Rand um den Marker
        mx, my = x0 + 10, y0 + 12
        q = 3.0
        for (ax, ay, bx, by) in ((mx - q, my - q, mx + 30 + q, my - q), (mx + 30 + q, my - q, mx + 30 + q, my + 30 + q),
                                 (mx + 30 + q, my + 30 + q, mx - q, my + 30 + q), (mx - q, my + 30 + q, mx - q, my - q)):
            n = 12
            for i in range(0, n, 2):
                t0, t1 = i / n, (i + 1) / n
                d.line([mm(ax + (bx - ax) * t0), mm(ay + (by - ay) * t0), mm(ax + (bx - ax) * t1), mm(ay + (by - ay) * t1)],
                       fill=0, width=mm(0.2))
        mk = Image.fromarray(marker_image(m.id, mm(MARKER_SIZE)))
        img.paste(mk, (mm(mx), mm(my)))
        # Pfeil nach oben = vom Roboter weg (+X)
        ax = mx + 15
        d.line([mm(ax), mm(y0 + 6.5), mm(ax), mm(y0 + 1)], fill=0, width=mm(0.5))
        d.polygon([(mm(ax), mm(y0)), (mm(ax - 1.5), mm(y0 + 2.5)), (mm(ax + 1.5), mm(y0 + 2.5))], fill=0)
        d.text((mm(mx + 36), mm(my + 2)), f"ID {m.id}", fill=0, font=_font(6))
        d.text((mm(mx + 36), mm(my + 12)), where[m.id], fill=0, font=_font(3))
        d.text((mm(mx + 36), mm(my + 17)), f"Mitte X {m.x:.0f} / Y {m.y:+.0f} mm", fill=0, font=_font(3))
    d.text((mm(15), mm(H * 25.4 / DPI - 22)),
           "Aufkleben: Markerkante 1 mm neben der Brettkante, Markermitte auf der Linie zwischen den Reihen.",
           fill=0, font=_font(3.2))
    d.text((mm(15), mm(H * 25.4 / DPI - 17)),
           "Matt drucken (kein Glanzpapier), flach aufkleben. Weisser Rand um den Marker muss frei bleiben.",
           fill=0, font=_font(3.2))
    return img


def charuco_sheet():
    """ChArUco-Tafel 9 x 6 Felder a 25 mm, Querformat."""
    from PIL import Image, ImageDraw
    W, H = mm(A4[1]), mm(A4[0])
    bw, bh = CHARUCO_SQUARES[0] * CHARUCO_SQUARE, CHARUCO_SQUARES[1] * CHARUCO_SQUARE
    board = charuco_board().generateImage((mm(bw), mm(bh)), marginSize=0, borderBits=1)
    img = Image.new("L", (W, H), 255)
    ox, oy = (A4[1] - bw) / 2, 22.0
    img.paste(Image.fromarray(board), (mm(ox), mm(oy)))
    d = ImageDraw.Draw(img)
    d.text((mm(ox), mm(6)), f"Kalibriertafel ChArUco {CHARUCO_SQUARES[0]}x{CHARUCO_SQUARES[1]}, "
                            f"Feld {CHARUCO_SQUARE:.0f} mm, Marker {CHARUCO_MARKER:.0f} mm ({CHARUCO_DICT})",
           fill=0, font=_font(4.5))
    d.text((mm(ox), mm(13)), "python -m vision.calibrate --camera 0   (Tafel flach auf Karton kleben)",
           fill=0, font=_font(3.2))
    _ruler(d, ox, oy + bh + 8)
    return img


def save(img, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path.with_suffix(".png"), dpi=(DPI, DPI))
    img.convert("RGB").save(path.with_suffix(".pdf"), resolution=DPI)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    save(marker_sheet(), a.out / "brettmarker")
    save(charuco_sheet(), a.out / "kalibriertafel")
    for n in ("brettmarker", "kalibriertafel"):
        print(f"{a.out / n}.pdf  (+ .png, {DPI} dpi)")


if __name__ == "__main__":
    main()
