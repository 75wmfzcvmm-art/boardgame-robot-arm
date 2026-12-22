"""Kollisionspruefung mit einfachen Huellkoerpern.

Arm und Finger werden als Kapseln (Strecke + Radius) modelliert, Spielfiguren als senkrechte
Zylinder, das Brett als Ebene. Das ist bewusst grob, aber konservativ (Huellkoerper sind
groesser als die echten Teile) und schnell genug, um jede Bahn vor der Ausfuehrung komplett
zu pruefen.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import BOARD, GEOM
from .kinematics import forward


@dataclass(frozen=True)
class Cylinder:
    """Senkrechter Zylinder (Spielfigur): Mittelpunkt x, y, Unterkante z0, Oberkante z1, Radius r."""
    x: float
    y: float
    z0: float
    z1: float
    r: float

    def moved(self, x: float, y: float, z0: float) -> "Cylinder":
        return Cylinder(x, y, z0, z0 + (self.z1 - self.z0), self.r)


@dataclass(frozen=True)
class Capsule:
    a: np.ndarray
    b: np.ndarray
    r: float
    name: str


def point_cylinder_distance(p: np.ndarray, c: Cylinder) -> float:
    """Abstand Punkt -> Zylinder (0 oder negativ = innen)."""
    dr = math.hypot(p[0] - c.x, p[1] - c.y) - c.r
    dz = max(c.z0 - p[2], p[2] - c.z1, 0.0)
    if dr <= 0 and dz == 0:
        # innen: negative Eindringtiefe
        return max(dr, max(c.z0 - p[2], p[2] - c.z1))
    return math.hypot(max(dr, 0.0), dz)


def capsule_cylinder_distance(cap: Capsule, c: Cylinder, step: float = 4.0) -> float:
    """Kleinster Abstand Kapselhuelle -> Zylinder (Abtastung entlang der Kapselachse, vektorisiert)."""
    L = float(np.linalg.norm(cap.b - cap.a))
    n = max(2, int(math.ceil(L / step)) + 1)
    s = np.linspace(0.0, 1.0, n)[:, None]
    p = cap.a[None, :] + s * (cap.b - cap.a)[None, :]
    dr = np.hypot(p[:, 0] - c.x, p[:, 1] - c.y) - c.r
    below, above = c.z0 - p[:, 2], p[:, 2] - c.z1
    dz = np.maximum(np.maximum(below, above), 0.0)
    outside = np.hypot(np.maximum(dr, 0.0), dz)
    inside = np.maximum(dr, np.maximum(below, above))      # negativ = Eindringtiefe
    d = np.where((dr <= 0) & (dz == 0), inside, outside)
    # Abtastfehler (max. halber Schritt) wird als Sicherheitsabzug beruecksichtigt
    return float(d.min()) - cap.r - step / 2


def cylinder_cylinder_distance(a: Cylinder, b: Cylinder) -> float:
    dr = math.hypot(a.x - b.x, a.y - b.y) - a.r - b.r
    dz = max(a.z0 - b.z1, b.z0 - a.z1, 0.0)
    if dr <= 0 and dz == 0:
        return dr  # Durchdringung (negativ)
    return math.hypot(max(dr, 0.0), dz)


def camera_capsules(f, cam=None) -> list[Capsule]:
    """Kamera auf der Handoberseite: Platine mit Bauteilen (Kapsel um das 32-mm-Quadrat) und
    Objektiv (geneigt). Die Halter-Fussplatte liegt innerhalb der Handgelenk-Kapsel."""
    from .config import CAMERA
    cam = cam or CAMERA
    t, u = f.tool_dir, f.up
    tilt = math.radians(cam.tilt_deg)
    axis = math.cos(tilt) * t - math.sin(tilt) * u          # Blickrichtung
    c0 = f.wrist + (cam.x_sensor - cam.back) * t + cam.z * u
    c1 = f.wrist + cam.x_sensor * t + cam.z * u
    pcb_r = cam.pcb / math.sqrt(2) + 0.5                       # halbe Diagonale + Reserve
    lens_r = cam.lens_d / 2 + 0.5
    l0 = c1 + axis * lens_r
    l1 = c1 + axis * (cam.lens_l - lens_r)
    return [Capsule(c0, c1, pcb_r, "Kamera"), Capsule(l0, l1, lens_r, "Kamera-Objektiv")]


def arm_shapes(q, half_open: float, g=GEOM) -> tuple[list[Capsule], list[tuple[str, Cylinder]]]:
    """Huellkoerper fuer Pose q und halbe Greiferoeffnung (mm).

    Arm, Handgelenk und Finger sind Kapseln. Das Greifergehaeuse ist ein flacher Kasten; bei
    senkrechtem Greifer (Normalfall bei Brettspielen) wird es exakt als Zylinder geprueft, sonst
    als Kapsel angenaehert."""
    f = forward(q, g)
    caps = [
        Capsule(f.shoulder, f.elbow, g.r_upper, "Oberarm"),
        Capsule(f.elbow, f.wrist, g.r_fore, "Unterarm"),
        Capsule(f.wrist, f.housing_top, g.r_wrist, "Handgelenk"),
    ]
    caps += camera_capsules(f)
    cyls: list[tuple[str, Cylinder]] = []
    if f.tool_dir[2] < -0.999:   # senkrecht nach unten
        cyls.append(("Greifergehaeuse", Cylinder(f.hand_end[0], f.hand_end[1], f.hand_end[2],
                                                 f.housing_top[2], g.housing_r)))
    else:
        caps.append(Capsule(f.housing_top, f.hand_end - f.tool_dir * g.housing_r * 0.5, g.housing_r,
                            "Greifergehaeuse"))
    fr = max(g.finger_depth, g.finger_width) / 2
    for sgn, nm in ((1, "Finger +"), (-1, "Finger -")):
        off = sgn * (half_open + g.finger_depth / 2) * f.close_dir
        tip = f.grip + off + f.tool_dir * g.finger_below_grip
        root = f.hand_end + off
        # Kapselradius ragt an den Enden ueber -> Strecke um den Radius kuerzen
        caps.append(Capsule(root + f.tool_dir * fr, tip - f.tool_dir * fr, fr, nm))
    return caps, cyls


def arm_capsules(q, half_open: float, g=GEOM) -> list[Capsule]:
    return arm_shapes(q, half_open, g)[0]


@dataclass
class Clearance:
    distance: float
    what: str


Shape = tuple  # Tuple[Cylinder, ...]: Huelle einer Figur aus mehreren Zylindern


def pose_clearance(q, half_open: float, obstacles: dict[str, Shape],
                   held: tuple[str, Shape] | None = None,
                   ignore: set[str] = frozenset(), board_z: float = BOARD.z) -> Clearance:
    """Kleinster Abstand der Pose zu Figuren, Brett und (falls gegriffen) der gehaltenen Figur
    zu den anderen Figuren.

    ``ignore``: Figuren, die zwischen die Finger duerfen (die gerade gegriffene/abgestellte). Dass
    sie dabei nicht oben ans Greifergehaeuse stossen, prueft der Planer einmal vorab
    (Figur steht dann genau mittig unter dem Greifer)."""
    best = Clearance(math.inf, "")

    def upd(d, what):
        nonlocal best
        if d < best.distance:
            best = Clearance(d, what)

    caps, cyls = arm_shapes(q, half_open)
    hid = held[0] if held else None
    for name, hc in cyls:
        upd(hc.z0 - board_z, f"{name} - Brett")
        for pid, shape in obstacles.items():
            if pid == hid or pid in ignore:
                continue
            for cyl in shape:
                upd(cylinder_cylinder_distance(hc, cyl), f"{name} - {pid}")
    for cap in caps:
        upd(min(cap.a[2], cap.b[2]) - cap.r - board_z, f"{cap.name} - Brett")
        span = np.linalg.norm(cap.b[:2] - cap.a[:2]) + cap.r
        for pid, shape in obstacles.items():
            if pid in ignore or pid == hid:
                continue
            c0 = shape[0]
            # Vorfilter in XY: Kapsel weit weg -> ueberspringen
            near = min(np.linalg.norm(cap.a[:2] - (c0.x, c0.y)), np.linalg.norm(cap.b[:2] - (c0.x, c0.y)))
            if near > span + c0.r + min(best.distance, 50.0):
                continue
            for cyl in shape:
                upd(capsule_cylinder_distance(cap, cyl), f"{cap.name} - {pid}")
    if held is not None:
        hshape = held[1]
        if hid not in ignore:   # steht die Figur noch/schon auf dem Brett, ist das kein Fehler
            upd(hshape[0].z0 - board_z, f"{hid} (gehalten) - Brett")
        for pid, shape in obstacles.items():
            if pid == hid:
                continue
            for a in hshape:
                for b in shape:
                    upd(cylinder_cylinder_distance(a, b), f"{hid} (gehalten) - {pid}")
    return best
