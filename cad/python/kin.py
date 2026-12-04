"""Kinematik: Gelenkwinkel aus Greifpunkt. Greifer senkrecht (von oben) oder waagrecht (von der Seite)."""
import math
from params import *

def target(file_i, rank_i, z_above_board):
    x = BOARD_EDGE + (rank_i + 0.5)*SQUARE
    y = (file_i - 3.5)*SQUARE
    return x, y, BOARD_Z + z_above_board

def ik(x, y, z, modus="senkrecht"):
    """Rueckgabe: Basis, Schulter abs, Unterarm abs, Greifer abs, Ellbogen rel."""
    r0 = math.hypot(x, y)
    r = math.sqrt(r0*r0 - ARM_YOFF**2)                 # Abstand in der versetzten Unterarmebene
    yaw = math.atan2(y, x) - math.atan2(ARM_YOFF, r)
    g = -math.pi/2 if modus == "senkrecht" else 0.0
    wr = r - L_GRIP*math.cos(g) + GRIP_ZOFF*math.sin(g)
    wz = z - L_GRIP*math.sin(g) - GRIP_ZOFF*math.cos(g)
    dx, dz = wr - SHOULDER[0], wz - SHOULDER[1]
    d = math.hypot(dx, dz)
    if d > L1 + L2 - 1 or d < abs(L1 - L2) + 1:
        raise ValueError(f"nicht erreichbar: d={d:.0f}")
    a = math.atan2(dz, dx)
    b = math.acos((L1*L1 + d*d - L2*L2)/(2*L1*d))
    t1 = a + b
    ex, ez = L1*math.cos(t1), L1*math.sin(t1)
    t2 = math.atan2(dz - ez, dx - ex)
    return yaw, t1, t2, g, t2 - t1

def gelenke(x, y, z, modus="senkrecht", roll=0.0):
    """Gelenkwinkel relativ (V3): Basis, Schulter, Ellbogen, Unterarm-Drehen (0), Nicken, Rollen."""
    yaw, t1, t2, g, _ = ik(x, y, z, modus)
    return yaw, t1, t2 - t1, 0.0, g - t2, roll
