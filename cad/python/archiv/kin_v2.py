"""Kinematik: Gelenkwinkel aus Greifpunkt. Greifer senkrecht (von oben) oder waagrecht (von der Seite)."""
import math
from params import *

def target(file_i, rank_i, z_above_board):
    x = BOARD_EDGE + (rank_i + 0.5)*SQUARE
    y = (file_i - 3.5)*SQUARE
    return x, y, BOARD_Z + z_above_board

def ik(x, y, z, modus="senkrecht"):
    """Rueckgabe: Basis, Schulter abs, Unterarm abs, Greifer abs, Ellbogen rel."""
    yaw = math.atan2(y, x)
    r = math.hypot(x, y)
    g = -math.pi/2 if modus == "senkrecht" else 0.0
    wr, wz = r - L_GRIP*math.cos(g), z - L_GRIP*math.sin(g)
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
    """Gelenkwinkel relativ: Basis, Schulter, Ellbogen, Handgelenk-Nicken, Handgelenk-Rollen."""
    yaw, t1, t2, g, _ = ik(x, y, z, modus)
    return yaw, t1, t2 - t1, g - t2, roll
