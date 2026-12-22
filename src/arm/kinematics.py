"""Vorwaerts- und Rueckwaertskinematik des 6-Achs-Arms.

Kette (Gelenke relativ, wie cad/python/kin.py):
  q0 Basis (Gieren um Z)
  q1 Schulter: Oberarmwinkel absolut zur Horizontalen
  q2 Ellbogen relativ zum Oberarm
  q3 Unterarm-Drehen (fuer Brettspiele immer 0)
  q4 Nicken relativ zum Unterarm
  q5 Rollen um die Greiferachse

Fuer q3 = 0 liegt der Arm in einer senkrechten Ebene; die Rueckwaertsrechnung ist dann
geschlossen loesbar (Zweigelenk-Planarproblem + Greiferwinkel). Wir verwenden immer
die Ellbogen-oben-Loesung.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import GEOM, JOINT_LIMITS_DEG, JOINTS, ArmGeometry

DOWN = -math.pi / 2  # Greifer senkrecht nach unten


class Unreachable(ValueError):
    pass


@dataclass
class Frames:
    """Wichtige Punkte einer Pose in Weltkoordinaten (mm)."""
    shoulder: np.ndarray
    elbow: np.ndarray
    wrist: np.ndarray        # Nickachse
    hand_end: np.ndarray     # Unterkante Greifergehaeuse (Fingerwurzel)
    housing_top: np.ndarray  # Oberkante Greifergehaeuse
    grip: np.ndarray         # Greifpunkt (Mitte zwischen den Fingern)
    tool_dir: np.ndarray     # Einheitsvektor Nickachse -> Greifpunkt
    close_dir: np.ndarray    # Einheitsvektor, in dem die Finger schliessen
    up: np.ndarray           # Handoberseite (Glied 3 +Z, rollt nicht mit): hier sitzt die Kamera


def _plane_to_world(yaw: float, r: float, z: float, y_off: float = 0.0) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([r * c - y_off * s, r * s + y_off * c, z])


def forward(q, g: ArmGeometry = GEOM) -> Frames:
    """Vorwaertskinematik. q: 6 Gelenkwinkel in rad (q3 muss 0 sein)."""
    yaw, t1, e, a4, p, roll = q
    if abs(a4) > 1e-9:
        raise NotImplementedError("Unterarm-Drehen != 0 wird fuer Brettspiele nicht verwendet")
    t2 = t1 + e                 # Unterarm absolut
    tg = t2 + p                 # Greifer absolut
    sr, sz = g.shoulder_r, g.shoulder_z
    er, ez = sr + g.l1 * math.cos(t1), sz + g.l1 * math.sin(t1)
    wr, wz = er + g.l2 * math.cos(t2), ez + g.l2 * math.sin(t2)
    gr = wr + g.l_grip * math.cos(tg) - g.grip_zoff * math.sin(tg)
    gz = wz + g.l_grip * math.sin(tg) + g.grip_zoff * math.cos(tg)
    lh = g.l_grip - g.housing_above_grip
    hr, hz = wr + lh * math.cos(tg), wz + lh * math.sin(tg)
    tr, tz = wr + (lh - g.housing_h) * math.cos(tg), wz + (lh - g.housing_h) * math.sin(tg)
    W = lambda r, z: _plane_to_world(yaw, r, z, g.arm_yoff)
    tool = np.array([math.cos(tg) * math.cos(yaw), math.cos(tg) * math.sin(yaw), math.sin(tg)])
    # Schliessrichtung bei roll = 0: quer zur Armebene; Rollen dreht um die Werkzeugachse
    side = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    up_in_plane = np.cross(tool, side)
    close = math.cos(roll) * side + math.sin(roll) * up_in_plane
    return Frames(W(sr, sz), W(er, ez), W(wr, wz), W(hr, hz), W(tr, tz), W(gr, gz), tool, close, up_in_plane)


def inverse(x: float, y: float, z: float, tool_pitch: float = DOWN,
            close_angle: float | None = None, g: ArmGeometry = GEOM) -> np.ndarray:
    """Rueckwaertskinematik fuer Greifpunkt (x, y, z).

    tool_pitch: absoluter Greiferwinkel (-pi/2 = von oben).
    close_angle: gewuenschte Schliessrichtung der Finger als Winkel in der XY-Ebene
                 (nur fuer Griff von oben). None -> Rollen = 0.
    """
    r0 = math.hypot(x, y)
    if r0 < abs(g.arm_yoff) + 1:
        raise Unreachable("Punkt liegt auf der Basisachse")
    r = math.sqrt(r0 * r0 - g.arm_yoff ** 2)
    yaw = math.atan2(y, x) - math.atan2(g.arm_yoff, r)
    tg = tool_pitch
    wr = r - g.l_grip * math.cos(tg) + g.grip_zoff * math.sin(tg)
    wz = z - g.l_grip * math.sin(tg) - g.grip_zoff * math.cos(tg)
    dx, dz = wr - g.shoulder_r, wz - g.shoulder_z
    d = math.hypot(dx, dz)
    if d > g.l1 + g.l2 - 1.0 or d < abs(g.l1 - g.l2) + 1.0:
        raise Unreachable(f"nicht erreichbar: Abstand Schulter-Handgelenk {d:.0f} mm")
    a = math.atan2(dz, dx)
    b = math.acos((g.l1 ** 2 + d * d - g.l2 ** 2) / (2 * g.l1 * d))
    t1 = a + b                                   # Ellbogen oben
    ex, ez = g.l1 * math.cos(t1), g.l1 * math.sin(t1)
    t2 = math.atan2(dz - ez, dx - ex)
    roll = 0.0
    if close_angle is not None:
        if abs(tg - DOWN) > 1e-6:
            raise ValueError("close_angle nur fuer Griff von oben")
        # von oben: Schliessrichtung = yaw + 90 Grad - roll (siehe forward)
        roll = wrap_pi_half((yaw + math.pi / 2) - close_angle)
    return np.array([yaw, t1, wrap(t2 - t1), 0.0, wrap(tg - t2), roll])


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def wrap_pi_half(a: float) -> float:
    """Parallelgreifer ist symmetrisch: Schliessrichtung phi und phi+180 sind gleich.
    Liefert den Winkel in [-90, 90) Grad, damit das Rollgelenk wenig dreht."""
    return (a + math.pi / 2) % math.pi - math.pi / 2


def check_limits(q, limits=JOINT_LIMITS_DEG) -> list[str]:
    """Liefert die Namen der Gelenke ausserhalb ihrer Grenzen (leer = ok)."""
    bad = []
    for name, v in zip(JOINTS, q):
        lo, hi = limits[name]
        if not (lo - 1e-6 <= math.degrees(v) <= hi + 1e-6):
            bad.append(f"{name}={math.degrees(v):.1f} (Grenze {lo:.0f}..{hi:.0f})")
    return bad
