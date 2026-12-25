"""Kinematik des Arms. Maße aus dem CAD (cad/python/params.py), alles in mm und Radiant.

Weltsystem: X zeigt vom Roboter zum Brett, Y nach links, Z nach oben, Ursprung in der Drehachse der Basis.
Gelenke: a1 Schulter (Oberarm gegen die Waagrechte), a2 Ellbogen, a4 Unterarm drehen, a5 Nicken, a6 Rollen.
"""
import math
import numpy as np

SCHULTER = (15.0, 80.0)          # X, Z der Schulterachse
L1, L2 = 330.0, 260.0            # Oberarm, Unterarm bis zur Nickachse
L_GREIF = 137.2                  # Nickachse bis Greifpunkt
SPITZE = 17.6                    # Fingerspitze unter dem Greifpunkt
X_ROLL = 55.0
KAM_X, KAM_Z, KAM_NEIG = 71.6, 44.05, math.radians(8)      # Objektiv am Handkörper (Glied 3)

GELENKE = ("basis", "schulter", "ellbogen", "unterarm", "nicken", "rollen")
GRENZEN = np.radians([(-100, 100), (10, 118), (-160, -12), (-95, 95), (-140, 25), (-95, 95)])
L_HALTUNG = np.radians([0, 90, -90, 0, -90, 0])            # Oberarm senkrecht, Unterarm waagrecht, Greifer nach unten


def _R(achse, w):
    c, s = math.cos(w), math.sin(w); T = np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[achse]
    T[i, i] = T[j, j] = c; T[i, j] = -s; T[j, i] = s
    return T


def _V(x, y, z): T = np.eye(4); T[:3, 3] = x, y, z; return T


def hand(q):
    """Lage des Handkörpers (Glied 3): Ursprung in der Nickachse, X zur Greiferspitze."""
    return (_R("z", q[0]) @ _V(SCHULTER[0], 0, SCHULTER[1]) @ _R("y", -q[1]) @ _V(L1, 0, 0) @ _R("y", -q[2])
            @ _R("x", q[3]) @ _V(L2, 0, 0) @ _R("y", -q[4]))


def vorwaerts(q):
    """Lage des Greifpunkts: X zur Spitze, Y in Richtung der Fingerbewegung."""
    return hand(q) @ _V(X_ROLL, 0, 0) @ _R("x", q[5]) @ _V(L_GREIF - X_ROLL, 0, 0)


def kamera(q):
    """Lage der Kamera nach OpenCV: Z in Blickrichtung, X nach rechts im Bild, Y nach unten im Bild."""
    T = hand(q) @ _V(42.0, 0, KAM_Z) @ _R("y", KAM_NEIG) @ _V(KAM_X - 42.0, 0, 0)
    A = np.eye(4); A[:3, :3] = np.array([[0, 0, 1], [-1, 0, 0], [0, -1, 0]])
    return T @ A


def rueckwaerts(x, y, z, a6=0.0):
    """Gelenkwinkel für einen Greifpunkt, Greifer senkrecht nach unten."""
    r = math.hypot(x, y)
    dx, dz = r - SCHULTER[0], z + L_GREIF - SCHULTER[1]
    d = math.hypot(dx, dz)
    if not abs(L1 - L2) + 1 < d < L1 + L2 - 1:
        raise ValueError(f"Punkt ({x:.0f}, {y:.0f}, {z:.0f}) ist nicht erreichbar")
    t1 = math.atan2(dz, dx) + math.acos((L1*L1 + d*d - L2*L2)/(2*L1*d))
    t2 = math.atan2(dz - L1*math.sin(t1), dx - L1*math.cos(t1))
    q = np.array([math.atan2(y, x), t1, t2 - t1, 0.0, -math.pi/2 - t2, a6])
    pruefe_grenzen(q)
    return q


def pruefe_grenzen(q):
    for n, w, (u, o) in zip(GELENKE, q, GRENZEN):
        if not u - 1e-9 <= w <= o + 1e-9:
            raise ValueError(f"Gelenk {n}: {math.degrees(w):.0f}° liegt außerhalb von {math.degrees(u):.0f}° bis {math.degrees(o):.0f}°")


def rollwinkel(yaw, richtung, vorher=None):
    """Rollwinkel, bei dem die Finger entlang `richtung` (Weltwinkel) greifen; 90-Grad-Schritte sind gleichwertig.
    `vorher`: Fingerrichtung beim Aufnehmen. Wird sie beibehalten, dreht sich die Figur (Springer!) nicht mit."""
    ziel = richtung if vorher is None else vorher
    kand = [yaw + math.pi/2 - ziel + k*math.pi/2 for k in range(-8, 9)]
    if vorher is not None:
        gleich = [k for k in (yaw + math.pi/2 - ziel + n*2*math.pi for n in (-1, 0, 1)) if abs(k) <= math.radians(90)]
        if gleich: return min(gleich, key=abs)
    return min(kand, key=lambda k: (round(abs(k), 6), k))


def fingerrichtung(q): return q[0] + math.pi/2 - q[5]
