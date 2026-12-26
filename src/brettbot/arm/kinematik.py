"""Kinematik des Arms V4. Maße aus dem CAD (cad/python/params.py), alles in mm und Radiant.

Weltsystem: X zeigt vom Roboter zum Brett, Y nach links, Z nach oben. Ursprung: Drehachse der Basis auf der Tischplatte.
Gelenke: a1 Schulter (Oberarm gegen die Waagrechte), a2 Ellbogen, a4 Unterarm drehen, a5 Nicken, a6 Rollen.
Der Oberarm liegt seitlich neben dem Arm. Das ändert an der Rechnung nichts, weil die Hand in der Ebene der Basisachse bleibt.
"""
import math
import numpy as np

SCHULTER = (0.0, 159.4)          # X, Z der Schulterachse (Z ab Tischplatte)
L1, L2 = 335.0, 265.0            # Oberarm, Unterarm bis zur Nickachse
L_GREIF = 137.2                  # Nickachse bis Greifpunkt
SPITZE = 17.6                    # Fingerspitze unter dem Greifpunkt
X_ROLL = 55.0
# Kamera am Handrumpf (Glied 3), dieselben Zahlen wie im CAD. Ändert sich dort etwas, meldet es tests/test_brettbot.py.
KAM_FUSS = 18.0 + 10.5                                     # Halterplatte: X_PLATE (kamera.py) + CAM_DX (hand4.py)
KAM_X = KAM_FUSS + 6.0 + 1.6 + 22.0                        # Vorderkante Objektiv: + STANDOFF + BOARD_T + LENS_L
KAM_Z = 44.05 + 3.4                                        # Mitte der Platine: Z_CAM + CAM_DZ
KAM_NEIG, KAM_R = math.radians(8), 8.0                     # CAM_TILT, halber LENS_D
LINSE = L_GREIF - KAM_FUSS - (KAM_X - KAM_FUSS)*math.cos(KAM_NEIG) - KAM_R*math.sin(KAM_NEIG)      # Unterkante Objektiv über dem Greifpunkt, 78 mm

GELENKE = ("basis", "schulter", "ellbogen", "unterarm", "nicken", "rollen")
GRENZEN = np.radians([(-110, 110), (12, 108), (-160, -8), (-90, 90), (-92, 91), (-150, 150)])
L_HALTUNG = np.radians([0, 90, -90, 0, -90, 0])            # Oberarm senkrecht, Unterarm waagrecht, Greifer nach unten
TURM = (110.0, 240.0)                                      # Radius und Höhe um die Basisachse, dort darf die Hand nicht hinein
TIEF = -8.0                                                # tiefster Punkt der Hand; etwas Luft für Winkelfehler vor dem Feinabgleich
KIPPEN = math.radians(15)                                  # so weit darf die Hand in Reisehöhe nach vorne kippen
PARKEN = np.radians([0, 100, -155, 0, -10, 0])             # zusammengeklappt, die Schulter trägt hier fast nichts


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
    T = hand(q) @ _V(KAM_FUSS, 0, KAM_Z) @ _R("y", KAM_NEIG) @ _V(KAM_X - KAM_FUSS, 0, 0)
    A = np.eye(4); A[:3, :3] = np.array([[0, 0, 1], [-1, 0, 0], [0, -1, 0]])
    return T @ A


def _winkel(x, y, z, a6, neigung):
    r = math.hypot(x, y); g = neigung - math.pi/2                 # g: Richtung der Hand gegen die Waagrechte
    dx, dz = r - L_GREIF*math.cos(g) - SCHULTER[0], z - L_GREIF*math.sin(g) - SCHULTER[1]
    d = math.hypot(dx, dz)
    if not abs(L1 - L2) + 1 < d < L1 + L2 - 1:
        raise ValueError(f"Punkt ({x:.0f}, {y:.0f}, {z:.0f}) ist nicht erreichbar")
    t1 = math.atan2(dz, dx) + math.acos((L1*L1 + d*d - L2*L2)/(2*L1*d))
    t2 = math.atan2(dz - L1*math.sin(t1), dx - L1*math.cos(t1))
    return np.array([math.atan2(y, x), t1, t2 - t1, 0.0, g - t2, a6])


def rueckwaerts(x, y, z, a6=0.0, neigung=0.0):
    """Gelenkwinkel für einen Greifpunkt. neigung = 0: Greifer senkrecht nach unten, positiv: Spitze nach vorne gekippt.

    Weit oben und weit außen müsste die Hand weiter abknicken, als sie kann. Dann kippt sie gerade so viel nach vorne wie nötig.
    In Greifhöhe kommt das nirgends vor, dort steht der Greifer immer senkrecht.
    """
    q = _winkel(x, y, z, a6, neigung); knick = GRENZEN[4][0] + math.radians(0.5)
    if q[4] < knick:
        u, o = neigung, neigung + KIPPEN
        for _ in range(30):
            m = (u + o)/2; u, o = (m, o) if _winkel(x, y, z, a6, m)[4] < knick else (u, m)
        q = _winkel(x, y, z, a6, o)
    pruefe_grenzen(q)
    return q


def pruefe_grenzen(q):
    for n, w, (u, o) in zip(GELENKE, q, GRENZEN):
        if not u - 1e-9 <= w <= o + 1e-9:
            raise ValueError(f"Gelenk {n}: {math.degrees(w):.0f}° liegt außerhalb von {math.degrees(u):.0f}° bis {math.degrees(o):.0f}°")
    H = hand(q)
    for x, z in ((0, 0), (X_ROLL, 0), (L_GREIF + SPITZE, 0), (KAM_X, KAM_Z)):            # Nickachse, Rollachse, Fingerspitze, Kamera
        p = H[:3, :3] @ (x, 0, z) + H[:3, 3]
        if p[2] < TIEF: raise ValueError(f"Die Hand käme {-p[2]:.0f} mm unter die Tischplatte")
        if math.hypot(p[0], p[1]) < TURM[0] and p[2] < TURM[1]: raise ValueError("Die Hand käme zu nah an den Schulterturm")


def rollwinkel(yaw, richtung, vorher=None):
    """Rollwinkel, bei dem die Finger entlang `richtung` (Weltwinkel) greifen; 90-Grad-Schritte sind gleichwertig.
    `vorher`: Fingerrichtung beim Aufnehmen. Wird sie beibehalten, dreht sich die Figur (Springer!) nicht mit."""
    ziel = richtung if vorher is None else vorher
    kand = [yaw + math.pi/2 - ziel + k*math.pi/2 for k in range(-8, 9)]
    if vorher is not None:
        gleich = [k for k in (yaw + math.pi/2 - ziel + n*2*math.pi for n in (-1, 0, 1)) if abs(k) <= GRENZEN[5][1]]
        if gleich: return min(gleich, key=abs)
    return min(kand, key=lambda k: (round(abs(k), 6), k))


def fingerrichtung(q): return q[0] + math.pi/2 - q[5]
