"""Kinematik V4 (analytisch). Winkel in rad: J1 Basis, J2 Schulter (vom Horizont), J3 Ellbogen relativ (negativ = gefaltet),
J4 Unterarm drehen, J5 Nicken relativ, J6 Rollen."""
import math
from params import *
def target(f, r, h):
    """Feld (0..7, 0..7), Hoehe ueber dem Brett -> Weltpunkt"""
    return BOARD_EDGE + (r + 0.5)*SQUARE, (f - 3.5)*SQUARE, BOARD_Z + h
def gelenke(x, y, z, modus="senkrecht", roll=0.0):
    g = -math.pi/2 if modus == "senkrecht" else 0.0
    r = math.hypot(x, y); yaw = math.atan2(y, x)
    dx, dz = r - L_GRIP*math.cos(g) - SHOULDER[0], z - L_GRIP*math.sin(g) - SHOULDER[1]
    d = math.hypot(dx, dz)
    if d > L1 + L2 - 0.5 or d < abs(L1 - L2) + 1: raise ValueError(f"nicht erreichbar d={d:.0f}")
    t1 = math.atan2(dz, dx) + math.acos((L1*L1 + d*d - L2*L2)/(2*L1*d))
    t2 = math.atan2(dz - L1*math.sin(t1), dx - L1*math.cos(t1))
    return yaw, t1, t2 - t1, 0.0, g - t2, roll
