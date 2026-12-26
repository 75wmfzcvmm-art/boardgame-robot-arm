"""Version 3: Doppelter Ellbogen (2x STS3215 koaxial), Unterarm mit Drehachse (STS3215 + Lager 6806),
Unterarm-Vorderteil mit Aufnahme fuer den Nickservo (STS3032).
Glied 2 (Unterarm hinten): Ursprung Ellbogenachse, X entlang Unterarm.
Glied 2b (Unterarm vorne): dreht um die X-Achse von Glied 2."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from arm import (box, cyl_y, holes_y, horn_pts, hex_pocket_y, halter, Y_HORNFACE, Y_CASETOP, Y_CASEBOT,
                 Y_PLATE_OUT, Y_PRONG_IN_H, Y_PRONG_OUT_H, GAP_ROT, PRONG_T)
import sts3032 as S

def trsf(rows):
    t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t

# ---------------- zweiter Ellbogenservo E2 (Horn nach +Y, um 180 Grad gedreht)
E2_BOT = 24.2                               # Gehaeuseunterseite E2 bei Y (Gegenlager-Hoerner 0,5 mm Luft)
_c2 = E2_BOT + 15.8                         # Y = z_s + _c2
Y2_CASETOP = SERVO_CASE_TOP + _c2           # 54.0
Y2_HORNFACE = HORN_FACE + _c2               # 55.7
Y2_PLATE_OUT = Y2_CASETOP + 4.0             # 58.0
Y2_PRONG_IN = Y2_PLATE_OUT + GAP_ROT        # 58.8
Y2_PRONG_OUT = Y2_PRONG_IN + PRONG_T        # 63.8

def e2_trsf(xj):
    return trsf([(-1, 0, 0, xj + SERVO_SHAFT_OFF), (0, 0, 1, _c2), (0, 1, 0, 0)])

def halter_doppel(xj):
    """Gelenkhalter fuer zwei Ellbogenservos, Rohr kommt von -X."""
    h = halter(xj)
    zr = SERVO_Y/2 + 0.3
    h = h.union(box(xj-38, xj+38, Y_PLATE_OUT, Y2_PLATE_OUT, zr, zr+4))
    h = h.union(box(xj-38, xj+38, Y_PLATE_OUT, Y2_PLATE_OUT, -zr-4, -zr))
    p2 = box(xj-13, xj+40, Y2_CASETOP, Y2_PLATE_OUT, -zr-4, zr+4)
    p2 = p2.cut(cyl_y(xj, 0, HORN_D/2+1.25, Y2_CASETOP-1, Y2_PLATE_OUT+1))
    mp = [(xj + SERVO_SHAFT_OFF - xs, ys) for xs, ys in SERVO_MOUNT]
    p2 = p2.cut(holes_y(mp, M2_CLEAR, Y2_CASETOP-1, Y2_PLATE_OUT+1))
    p2 = p2.cut(holes_y(mp, M2_HEAD_D, Y2_PLATE_OUT-M2_HEAD_CB, Y2_PLATE_OUT+1))
    h = h.union(p2)
    # Kabelfenster zwischen den Servos (vorne und hinten offen) bleiben frei: Rippen nur oben/unten
    return h

# ---------------- Unterarm hinten (zwei Haelften), Rollservo R4
XC0, XC1 = 85.0, 97.0                       # Quersteg
R4_BOT = 109.0                              # Gehaeuseunterseite R4 (Stecker zeigen zum Ellbogen)
_d4 = R4_BOT + 15.8
X4_TOP = SERVO_CASE_TOP + _d4               # 141.8
X4_HORN = HORN_FACE + _d4                   # 143.5
X4_PLATE = X4_TOP + 4.0                     # 145.8
BRG = (30.0, 42.0, 7.0)                     # Duennringlager 6806-2RS (DIN 625-1)
BRG_SEAT = 42.15
BRG_X0 = 172.0
HOUSING_END = BRG_X0 + BRG[2] + 3.0         # 182
WALL_Y = SERVO_Y/2 + 0.3                    # 12.7
HZ0, HZ1 = -14.0, 39.5                      # Gehaeuse unten/oben (Servo Z -10.2 .. 35.2)

def r4_trsf():
    """Servo-x -> -Z, Servo-y -> +Y, Servo-z -> +X."""
    return trsf([(0, 0, 1, _d4), (0, 1, 0, 0), (-1, 0, 0, SERVO_SHAFT_OFF)])

def _prong_xz(xc, y0, y1):
    return (cq.Workplane("XZ").workplane(offset=-y0).circle(13).extrude(-(y1-y0))
            .union(box(0, xc, y0, y1, -11, 11)))

def _housing(y0, y1):
    h = box(XC1, X4_PLATE, y0, y1, HZ0, HZ1)
    inner = box(XC1 - 1, X4_TOP, -WALL_Y, WALL_Y, HZ0 + 3.5, HZ1 - 4.0)
    h = h.cut(inner)
    tube = cq.Workplane("YZ").workplane(offset=X4_PLATE).circle(25).extrude(HOUSING_END - X4_PLATE)
    tube = tube.intersect(box(X4_PLATE - 1, HOUSING_END + 1, y0, y1, -30, 30))
    h = h.union(tube)
    lug = box(150, 166, y0, y1, 24, 32).union(box(150, 166, y0, y1, -32, -24))
    h = h.union(lug.intersect(box(149, 167, max(y0, -8), min(y1, 8), -40, 40)))
    # Bohrungen: Innenraum, Lagersitz, Bord
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_PLATE - 0.1).circle(18).extrude(BRG_X0 - X4_PLATE + 0.1))
    h = h.cut(cq.Workplane("YZ").workplane(offset=BRG_X0).circle(BRG_SEAT/2).extrude(BRG[2]))
    h = h.cut(cq.Workplane("YZ").workplane(offset=BRG_X0 + BRG[2] - 0.1).circle(37/2).extrude(5))
    # Hornplatte R4
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_TOP - 1).circle(HORN_D/2 + 1.25).extrude(10))
    mp = [(ys, SERVO_SHAFT_OFF - xs) for xs, ys in SERVO_MOUNT]
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_TOP - 1).pushPoints(mp).circle(M2_CLEAR/2).extrude(10))
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_PLATE - M2_HEAD_CB).pushPoints(mp).circle(M2_HEAD_D/2).extrude(5))
    # Kabelfenster seitlich hinter dem Servo
    h = h.cut(box(XC1 + 2, R4_BOT - 3, -30, 30, 0, 28))
    return h

JOINT_CB = [(XC0 + 6, 6.0), (XC0 + 6, -6.0)]           # Quersteg (X, Z)
JOINT_LUG = [(158.0, 28.0), (158.0, -28.0)]            # Laschen am Lagerrohr

def unterarm_links():
    g = cyl_y(0, 0, 19.5/2, Y_PRONG_IN_H, Y_HORNFACE)
    g = g.union(_prong_xz(XC0, Y_PRONG_OUT_H, Y_PRONG_IN_H))
    g = g.union(box(XC0, XC1, Y_PRONG_OUT_H, 0, -11, 11))
    g = g.union(_housing(-WALL_Y - 4.0, 0))
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y_PRONG_OUT_H - 1, Y_HORNFACE + 0.1))
    g = g.cut(holes_y(hp, M3_HEAD_D, Y_PRONG_OUT_H - 1, Y_HORNFACE - 3.4))
    g = g.cut(cyl_y(0, 0, 3.4, Y_HORNFACE - HORN_SCREW_HEAD[1] - 0.5, Y_HORNFACE + 0.1))
    g = g.cut(holes_y(JOINT_CB, M3_CLEAR, -30, 0.1)).cut(holes_y(JOINT_CB, M3_HEAD_D, -30, -14.0))     # M3x20
    g = g.cut(holes_y(JOINT_LUG, M3_CLEAR, -10, 0.1))                                                # M3x12
    return g

def unterarm_rechts():
    g = cyl_y(0, 0, 19.5/2, Y2_HORNFACE, Y2_PRONG_IN)
    g = g.union(_prong_xz(XC0, Y2_PRONG_IN, Y2_PRONG_OUT))
    g = g.union(box(XC0, XC1, 0, Y2_PRONG_OUT, -11, 11))
    g = g.union(_housing(0, WALL_Y + 4.0))
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y2_HORNFACE - 0.1, Y2_PRONG_OUT + 1))
    g = g.cut(holes_y(hp, M3_HEAD_D, Y2_HORNFACE + 3.4, Y2_PRONG_OUT + 1))
    g = g.cut(cyl_y(0, 0, 3.4, Y2_HORNFACE - 0.1, Y2_HORNFACE + HORN_SCREW_HEAD[1] + 0.5))
    g = g.cut(holes_y(JOINT_CB + JOINT_LUG, INSERT_HOLE, -0.1, INSERT_DEPTH))
    g = g.cut(holes_y(JOINT_CB + JOINT_LUG, 3.2, -0.1, INSERT_DEPTH + 3))
    return g

# ---------------- Unterarm vorne (dreht mit R4), Nickservo P (STS3032)
P_X = L2                                    # Nickachse
P_Y0 = 11.25                                # Servo-Unterseite bei Y (Horn zeigt nach -Y)
P_HORN_Y = P_Y0 - S.HORN_TOP                # -16.25
P_EAR_Y = P_Y0 - S.EAR_Z0                   # -4.25 (Auflage der Laschen)
PIN_WALL = (12.0, 19.0)                     # Wand mit Einsatz fuer ISO 7379-4-M3-6 (Gewinde 7 mm)

def p_trsf():
    """STS3032: x -> +X (Welle bei P_X), y -> +Z, z -> -Y."""
    return trsf([(1, 0, 0, P_X - S.SHAFT_X), (0, 0, -1, P_Y0), (0, 1, 0, 0)])

def unterarm_vorne():
    v = cq.Workplane("YZ").workplane(offset=X4_HORN).circle(19.5/2).extrude(X4_PLATE + GAP_ROT - X4_HORN)
    v = v.union(cq.Workplane("YZ").workplane(offset=X4_PLATE + GAP_ROT).circle(BRG[0]/2).extrude(HOUSING_END + 1 - X4_PLATE - GAP_ROT))
    v = v.union(cq.Workplane("YZ").workplane(offset=165.0).circle(33/2).extrude(BRG_X0 - 165.0))
    beam = (cq.Workplane("YZ").workplane(offset=HOUSING_END + 0.8).rect(26, 26).extrude(P_X - 22 - HOUSING_END - 0.8)
            .edges("|X").fillet(6))
    beam = beam.cut(box(HOUSING_END + 5, P_X - 26, -9, 9, -9, 9))
    v = v.union(beam)
    # Nickservo-Aufnahme
    bx0, bx1 = P_X - 22, P_X + 10.5
    plate = box(bx0, bx1, P_EAR_Y, P_EAR_Y + 3, -7, 7)
    cut_x0 = P_X - S.SHAFT_X - S.BODY_L/2 - 0.2
    plate = plate.cut(box(cut_x0, cut_x0 + S.BODY_L + 0.4, P_EAR_Y - 1, P_EAR_Y + 4, -S.BODY_W/2 - 0.2, S.BODY_W/2 + 0.2))
    ears = [(P_X - S.SHAFT_X + s*S.EAR_HOLE_X, 0) for s in (1, -1)]
    plate = plate.cut(holes_y(ears, 1.8, P_EAR_Y - 1, P_EAR_Y + 4))          # M2 Blechschrauben (Annahme)
    rails = box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], S.BODY_W/2 + 0.5, S.BODY_W/2 + 3.5)
    rails = rails.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], -S.BODY_W/2 - 3.5, -S.BODY_W/2 - 0.5))
    wall = box(P_X - 12, P_X + 6, PIN_WALL[0], PIN_WALL[1], -9, 9)
    wall = wall.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[1], -9, 9).cut(box(bx0 - 1, P_X + 1, P_EAR_Y - 1, PIN_WALL[0] + 0.01, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3)))
    wall = wall.cut(holes_y([(P_X, 0)], INSERT_HOLE, PIN_WALL[0] - 1, PIN_WALL[1] + 1))   # Einsatz fuer Passschulterschraube
    v = v.union(plate).union(rails).union(wall)
    # Fase oben am Traegerende: Freigang fuer den Handkoerper beim Nicken > 95 Grad (waagrechtes Greifen nah am Roboter)
    fase = (cq.Workplane("XZ").polyline([(P_X - 44, 14.5), (P_X - 21, 6.6), (P_X - 21, 30), (P_X - 44, 30)]).close()
            .extrude(30, both=True))
    v = v.cut(fase)
    v = v.cut(box(P_X - S.SHAFT_X - S.BODY_L/2 - 0.3, P_X - S.SHAFT_X + S.BODY_L/2 + 0.3, P_HORN_Y - 1, P_Y0 + 0.3, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3))
    # Hornschrauben R4 von vorne (lange Senkungen)
    hp = [(z, y) for y, z in horn_pts()]
    hp = [(p[1], p[0]) for p in hp]
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN - 0.1).pushPoints(hp).circle(3.2/2).extrude(HOUSING_END + 10 - X4_HORN))
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN + 3.4).pushPoints(hp).circle(M3_HEAD_D/2).extrude(HOUSING_END + 10 - X4_HORN))
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN - 0.1).circle(3.4).extrude(HORN_SCREW_HEAD[1] + 0.5))
    return v

def rohr_lager():
    """Referenzkoerper Lager 6806."""
    return (cq.Workplane("YZ").workplane(offset=BRG_X0).circle(BRG[1]/2).circle(BRG[0]/2).extrude(BRG[2])).val()
