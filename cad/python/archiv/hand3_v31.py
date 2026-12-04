"""Version 3: Hand (Glied 3, Nickachse = Ursprung) und Greifer (Glied 4, Rollhorn = Ursprung), beide mit STS3032.
Glied 3: X zur Greiferspitze, Y = Nickachse. Glied 4: dreht um X von Glied 3."""
import cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from arm import box, cyl_y, holes_y
import sts3032 as S

def trsf(rows):
    t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t

# ---------------- Hand
HORN_PRONG = (-20.25, -16.25)              # liegt auf dem Horn des Nickservos (Hornflaeche Y -16,25)
PIN_PRONG = (20.0, 25.0)                   # Lagerzinke, Passschulterschraube ISO 7379-4-M3-6
CB_X = (15.5, 21.5)                        # Quersteg (Freigang zur Nickservo-Aufnahme ca. 3 mm)
R_BOT = 22.0                               # Unterseite Rollservo
R_PLATE = (R_BOT + S.EAR_Z0 - 4.0, R_BOT + S.EAR_Z0)   # 33,5 .. 37,5
X_ROLL = R_BOT + S.HORN_TOP                # 49,5 = Ursprung Glied 4
HZ = (-12.5, 24.0)                         # Hoehe des Handkoerpers (Rollservo liegt bei Z -6 .. 17,2)
CB_SCREWS = [(18.5, -8.0), (18.5, 19.5)]   # Lagerzinke an Quersteg, M3x10 in Einsatz

def roll_trsf():
    """STS3032 Rollen: z -> +X, y -> +Y, x -> -Z (Welle auf der X-Achse)."""
    return trsf([(0, 0, 1, R_BOT), (0, 1, 0, 0), (-1, 0, 0, S.SHAFT_X)])

def _prong(y0, y1, r):
    p = cq.Workplane("XZ").workplane(offset=-y0).circle(r).extrude(-(y1 - y0))
    return p.union(box(0, CB_X[1], y0, y1, -r, r))

def hand_koerper():
    h = _prong(*HORN_PRONG, 12.0)
    h = h.union(box(*CB_X, HORN_PRONG[0], PIN_PRONG[0], *HZ))
    h = h.union(box(CB_X[1] - 0.1, R_PLATE[0] + 0.1, -9.5, -6.5, *HZ))                 # Seitenwand -Y
    plate = box(*R_PLATE, -9.5, 9.5, *HZ)
    plate = plate.cut(box(R_PLATE[0] - 1, R_PLATE[1] + 1, -S.BODY_W/2 - 0.25, 20, -6.3, 17.5))   # Schlitz, nach +Y offen
    h = h.union(plate)
    # Freiraum fuer Rollservo (Koerper Z -6..17,2), nach +Y offen zum Einschieben
    h = h.cut(box(CB_X[1], R_PLATE[1] + 1, -S.BODY_W/2 - 0.25, 30, -6.3, 17.5))
    # Laschenbohrungen Rollservo (Blechschraube ST2,2 ISO 7049)
    ears = [(R_PLATE[1], S.SHAFT_X - s*S.EAR_HOLE_X) for s in (1, -1)]
    h = h.cut(cq.Workplane("YZ").workplane(offset=R_PLATE[0] - 1).pushPoints([(0, z) for _, z in ears]).circle(0.9).extrude(6))
    # Hornschrauben Nickservo (2x M2 bei X +-7) + Freiraum Mittelschraube
    hp = [(x, 0.0) for x, _ in S.HORN_HOLES]
    h = h.cut(holes_y(hp, M2_CLEAR, HORN_PRONG[0] - 1, HORN_PRONG[1] + 1))
    h = h.cut(holes_y(hp, M2_HEAD_D, HORN_PRONG[0] - 1, HORN_PRONG[0] + M2_HEAD_CB))
    h = h.cut(cyl_y(0, 0, 3.0, HORN_PRONG[1] - S.HORN_SCREW_HEAD[1] - 0.5, HORN_PRONG[1] + 0.1))
    # Einsaetze fuer die Lagerzinke
    h = h.cut(holes_y(CB_SCREWS, INSERT_HOLE, PIN_PRONG[0] - INSERT_DEPTH, PIN_PRONG[0] + 0.1))
    # Kabeldurchlass Rollservo nach hinten
    h = h.cut(box(CB_X[0] - 1, CB_X[1] + 1, -4, 4, 0, 12))
    # Aussenkanten runden (Optik)
    h = h.intersect(box(-13, R_PLATE[1], HORN_PRONG[0], PIN_PRONG[0], HZ[0], HZ[1]).edges("|Y").fillet(5.0))
    return h

def hand_lagerzinke():
    z = _prong(*PIN_PRONG, 10.0)
    z = z.union(box(*CB_X, *PIN_PRONG, *HZ))
    z = z.cut(holes_y([(0, 0)], 4.1, PIN_PRONG[0] - 1, PIN_PRONG[1] + 1))                # Schulter d1 = 4 f9
    z = z.cut(holes_y(CB_SCREWS, M3_CLEAR, PIN_PRONG[0] - 1, PIN_PRONG[1] + 1))
    z = z.cut(holes_y(CB_SCREWS, M3_HEAD_D, PIN_PRONG[1] - 2.0, PIN_PRONG[1] + 1))
    z = z.intersect(box(-13, CB_X[1], *PIN_PRONG, *HZ).edges("|Y").fillet(5.0))
    return z

# ---------------- Greifer (Glied 4)
G_SERVO = (26.0, -8.0, 14.0)               # Welle X, Welle Y, Servo-Unterseite Z
GRIP_X = 55.0
PAD = (45.0, 65.0, 10.0, 4.0)              # Backe X0, X1, Innenabstand/2, Dicke
PAD_Z = (-16.5, 10.0)
L_GRIP3 = X_ROLL + GRIP_X                  # 104,5
GRIP_ZOFF = sum(PAD_Z)/2                   # -3,25
PL_Z = (-1.5, 2.5)

def greifer_servo_trsf():
    """STS3032 Greifer: x -> +X, y -> -Y, z -> -Z (Horn zeigt nach unten)."""
    xg, yg, zb = G_SERVO
    return trsf([(1, 0, 0, xg - S.SHAFT_X), (0, -1, 0, yg), (0, 0, -1, zb)])

def _gs_body_box(m=0.25):
    xg, yg, zb = G_SERVO
    x0 = xg - S.SHAFT_X - S.BODY_L/2
    return (x0 - m, x0 + S.BODY_L + m, yg - S.BODY_W/2 - m, yg + S.BODY_W/2 + m)

def greifer_koerper():
    g = cq.Workplane("YZ").circle(12.0).extrude(4.0)                                      # Flansch auf Rollhorn
    g = g.union(box(3.9, 40.0, -16.0, 16.0, *PL_Z))
    x0, x1, y0, y1 = _gs_body_box()
    g = g.cut(box(x0, x1, y0, y1, -20, 20))
    ears = [(G_SERVO[0] - S.SHAFT_X + s*S.EAR_HOLE_X, G_SERVO[1]) for s in (1, -1)]
    g = g.cut(cq.Workplane("XY").workplane(offset=PL_Z[0] - 1).pushPoints(ears).circle(0.9).extrude(5))
    # fester Finger
    a, b, gap, t = PAD
    g = g.union(box(35.0, b, gap, gap + t, *PAD_Z))
    g = g.union(box(35.0, a, gap - 2, gap + t, *PL_Z))
    # Hornschrauben Rollservo (Y 0, Z +-7) und Mittelschraube
    hp = [(0, s*7.0) for s in (1, -1)]
    g = g.cut(cq.Workplane("YZ").workplane(offset=-0.1).pushPoints(hp).circle(M2_CLEAR/2).extrude(5))
    g = g.cut(cq.Workplane("YZ").workplane(offset=4.0 - M2_HEAD_CB).pushPoints(hp).circle(M2_HEAD_D/2).extrude(3))
    g = g.cut(cq.Workplane("YZ").workplane(offset=-0.1).circle(3.0).extrude(S.HORN_SCREW_HEAD[1] + 0.5))
    g = g.intersect(box(-1, PAD[1], -16.0, PAD[2] + PAD[3], PAD_Z[0], 15).edges("|Z").fillet(3.0))
    return g

def greifer_backe():
    xg, yg, zb = G_SERVO
    zh = zb - S.HORN_TOP                    # Hornflaeche -13,5
    a, b, gap, t = PAD
    arm_ = cq.Workplane("XY").workplane(offset=zh - 3.0).center(xg, yg).circle(10.0).extrude(3.0)
    arm_ = arm_.union(box(xg, a + 5, -gap - t - 2, yg + 2, zh - 3.0, zh))
    pad = box(a, b, -gap - t, -gap, PAD_Z[0], PAD_Z[1])
    g = arm_.union(pad)
    hh = [(xg + x, yg + y) for x, y in S.HORN_HOLES]
    g = g.cut(cq.Workplane("XY").workplane(offset=zh - 4).pushPoints(hh).circle(M2_CLEAR/2).extrude(5))
    g = g.cut(cq.Workplane("XY").workplane(offset=zh - 4).pushPoints(hh).circle(M2_HEAD_D/2).extrude(1.0 + M2_HEAD_CB - 0.1))
    g = g.cut(cq.Workplane("XY").workplane(offset=zh - 4).center(xg, yg).circle(3.0).extrude(5))  # Zugang Mittelschraube
    return g
