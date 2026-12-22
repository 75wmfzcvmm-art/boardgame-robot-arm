"""Lage der Handkamera aus der Armpose und die Maske der eigenen Hand im Bild.

Kamera, Finger und Greifergehaeuse sitzen auf derselben Hand: in der Scanpose verdecken die Finger
immer denselben Bildbereich (unten in der Mitte). ``hand_mask`` berechnet diesen Bereich aus der
Geometrie (Lochkamera, ``arm.config.CAMERA``), damit die Zugerkennung verdeckte Felder aus einer
zweiten Aufnahme nimmt.
"""
from __future__ import annotations

import math

import numpy as np

from arm.config import CAMERA, GEOM
from arm.kinematics import forward


def camera_frame(q):
    """Optisches Zentrum C und Achsen (Blickrichtung f, Bild-rechts r, Bild-unten d) in Weltkoordinaten."""
    fr = forward(q)
    tool = fr.tool_dir / np.linalg.norm(fr.tool_dir)
    up = fr.up / np.linalg.norm(fr.up)
    tilt = math.radians(CAMERA.tilt_deg)
    C = fr.wrist + CAMERA.x_optical * tool + CAMERA.z * up
    f = math.cos(tilt) * tool - math.sin(tilt) * up
    down = -(up - (up @ f) * f)
    down /= np.linalg.norm(down)
    right = np.cross(down, f)
    return C, f, right, down, fr


def focal_px(width: int, hfov_deg: float = CAMERA.hfov_deg) -> float:
    return (width / 2) / math.tan(math.radians(hfov_deg) / 2)


def project(points, q, size, K=None):
    """Weltpunkte -> Pixel (Lochkamera). ``K``: Kameramatrix nach Kalibrierung, sonst Nennwerte."""
    C, f, right, down, _ = camera_frame(q)
    W, H = size
    if K is None:
        fx = fy = focal_px(W)
        cx, cy = W / 2, H / 2
    else:
        fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    v = np.asarray(points, dtype=float) - C
    z = v @ f
    ok = z > 15.0
    u = cx + fx * (v @ right) / np.where(ok, z, 1.0)
    w = cy + fy * (v @ down) / np.where(ok, z, 1.0)
    return np.stack([u, w], axis=-1), ok


def _box_quads(center, ax, ay, az, hx, hy, hz, step=6.0):
    """Oberflaeche eines Quaders als kleine Vierecke (Welt), damit Flaechen nahe an der Kamera
    stueckweise abgeschnitten werden koennen."""
    quads = []
    axes = [(ax, hx), (ay, hy), (az, hz)]
    for k in range(3):
        n, hn = axes[k]
        (u, hu), (v, hv) = axes[(k + 1) % 3], axes[(k + 2) % 3]
        nu, nv = max(1, int(2 * hu / step)), max(1, int(2 * hv / step))
        for sgn in (-1, 1):
            c = center + sgn * hn * n
            for i in range(nu):
                for j in range(nv):
                    a0, a1 = -hu + 2 * hu * i / nu, -hu + 2 * hu * (i + 1) / nu
                    b0, b1 = -hv + 2 * hv * j / nv, -hv + 2 * hv * (j + 1) / nv
                    quads.append([c + a0 * u + b0 * v, c + a1 * u + b0 * v, c + a1 * u + b1 * v, c + a0 * u + b1 * v])
    return quads


def hand_quads(q, half_open: float) -> np.ndarray:
    """Greifergehaeuse (45 x 37 mm, ``housing_h`` hoch) und beide Finger als Vierecke (N x 4 x 3)."""
    fr = forward(q)
    t, cl = fr.tool_dir, fr.close_dir
    side = np.cross(t, cl)
    quads = _box_quads(fr.hand_end - t * GEOM.housing_h / 2, t, cl, side,
                       GEOM.housing_h / 2, 22.5, GEOM.housing_above_grip)
    for sgn in (-1, 1):
        c0 = fr.grip + sgn * cl * (half_open + GEOM.finger_depth / 2)
        mid = (GEOM.finger_len / 2 - GEOM.finger_below_grip)
        quads += _box_quads(c0 - t * mid, t, cl, side, GEOM.finger_len / 2, GEOM.finger_depth / 2,
                            GEOM.finger_width / 2)
    return np.array(quads)


def hand_polygons(q, half_open: float, size, K=None):
    """Bildpolygone der Hand (nur Vierecke ganz vor der Kamera)."""
    qs = hand_quads(q, half_open)
    uv, ok = project(qs.reshape(-1, 3), q, size, K)
    uv, ok = uv.reshape(-1, 4, 2), ok.reshape(-1, 4).all(axis=1)
    W, H = size
    keep = ok & (uv[..., 0].max(axis=1) > -W) & (uv[..., 0].min(axis=1) < 2 * W) & \
        (uv[..., 1].max(axis=1) > -H) & (uv[..., 1].min(axis=1) < 2 * H)
    return uv[keep]


def hand_mask(q, half_open: float, size, K=None, grow_px: int | None = None) -> np.ndarray:
    """Binaermaske (H x W, uint8 255 = verdeckt) der eigenen Hand im (entzerrten) Bild."""
    import cv2
    W, H = size
    mask = np.zeros((H, W), np.uint8)
    for poly in hand_polygons(q, half_open, size, K):
        cv2.fillConvexPoly(mask, np.round(poly).astype(np.int32), 255)
    g = grow_px if grow_px is not None else int(W * 0.02)      # Reserve: Geometrie ist Naeherung
    if g > 0:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * g + 1, 2 * g + 1)))
    return mask
