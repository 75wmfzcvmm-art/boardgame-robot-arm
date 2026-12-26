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
HORN_PRONG = (-23.0, -19.0)                # liegt auf dem Horn des Nickservos (Hornflaeche Y -19,0, V3.8)
PIN_PRONG = (22.1, 29.9)                   # Lagerzinke mit 608, Achse: Zylinderstift ISO 8734 8x16 in der Unterarmwand
PIN_BRG = (22.9, 29.9)                     # 608 in der Lagerzinke (Sitz von aussen, Bord innen)
CB_X = (15.5, 21.5)                        # Quersteg (Freigang zur Nickservo-Aufnahme ca. 3 mm)
R_BOT = 22.0                               # Unterseite Rollservo
R_PLATE = (R_BOT + S.EAR_Z0 - 4.0, R_BOT + S.EAR_Z0)   # V3.8: 39,0 .. 43,0
X_ROLL = R_BOT + S.HORN_TOP                # V3.8: 55,0 = Ursprung Glied 4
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
    ears = [(hy, S.SHAFT_X - hx) for hx, hy in S.EAR_HOLES]                       # V3.8b: 4 Laschenloecher (Y, Z)
    h = h.cut(cq.Workplane("YZ").workplane(offset=R_PLATE[0] - 1).pushPoints(ears).circle(0.9).extrude(6))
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
    h = h.intersect(box(-13, R_PLATE[1], HORN_PRONG[0], PIN_PRONG[0], HZ[0], HZ[1]).edges("|Y and <X").fillet(5.0))   # V3.8: nur hinten, Laschenauflage vorher nur 42 %
    # Rolllager 6804-2RS: Ring vorne, zwei Arme zur Rollservo-Platte (Servo wird weiter von +Y eingeschoben)
    ring = cq.Workplane("YZ").workplane(offset=RB_LIP).circle(RB_RING_R).extrude(RB_X1 - RB_LIP)
    ring = ring.cut(cq.Workplane("YZ").workplane(offset=RB_X0).circle(RB_SEAT/2).extrude(RB_X1 - RB_X0 + 1))
    ring = ring.cut(cq.Workplane("YZ").workplane(offset=RB_LIP - 1).circle(13.5).extrude(RB_X0 - RB_LIP + 1.01))
    arms = box(R_PLATE[0], RB_X0, -16.8, -12.8, -6, 6).union(box(R_PLATE[0], RB_X0, -6, 6, -16.8, -12.8))   # V3.7b: endeten 0,2 mm im Lagersitz
    arms = arms.union(box(*R_PLATE, -16.8, -9.4, -6, 6)).union(box(*R_PLATE, -6, 6, -16.8, -12.4))
    h = h.union(ring).union(arms)
    # V3.6: Einsaetze fuer den Kamerahalter (Dach, von oben)
    import kamera
    h = h.cut(kamera.hand_einsaetze())
    return h

def hand_lagerzinke():
    z = _prong(*PIN_PRONG, 14.0)
    z = z.union(box(*CB_X, *PIN_PRONG, *HZ))
    z = z.cut(cyl_y(0, 0, BEARING_PRESS/2, PIN_BRG[0], PIN_PRONG[1] + 1))                   # Sitz 608
    z = z.cut(cyl_y(0, 0, 8.5, PIN_PRONG[0] - 1, PIN_BRG[0] + 0.01))                      # Bord, Scheibe ISO 7089-8 passt durch
    z = z.cut(holes_y(CB_SCREWS, M3_CLEAR, PIN_PRONG[0] - 1, PIN_PRONG[1] + 1))
    z = z.cut(holes_y(CB_SCREWS, M3_HEAD_D, PIN_PRONG[1] - 2.0, PIN_PRONG[1] + 1))
    z = z.intersect(box(-13, CB_X[1], *PIN_PRONG, *HZ).edges("|Y").fillet(5.0))
    return z

# ---------------- Rolllager (Duennringlager 6804-2RS, 20x32x7, DIN 625-1)
RBRG = (20.0, 32.0, 7.0)
RB_SEAT = 32.20                            # Testdruck 16.12.: passt perfekt (6804)
RB_X0 = X_ROLL + 5.5                       # 60,5 Lager innen
RB_X1 = RB_X0 + RBRG[2]                    # 62,0 Lager aussen = Ringende
RB_LIP = RB_X0 - 0.8                       # Bord fuer den Aussenring (Bohrung 27 > Flansch 24)
RB_RING_R = 18.5

def rollflansch():
    """Glied 4, Teil 1: Flansch auf dem Rollhorn, Bund am Innenring, Zapfen 20 im Lager. Greifer wird vorne angeschraubt."""
    f = cq.Workplane("YZ").circle(12.0).extrude(4.0)
    f = f.union(cq.Workplane("YZ").workplane(offset=4.0).circle(11.5).extrude(1.45))
    f = f.union(cq.Workplane("YZ").workplane(offset=5.45).circle(RBRG[0]/2).extrude(FL_X1 - 5.45))
    hp = [(0, x) for x, _ in S.HORN_HOLES]                                   # Hornschrauben M2x6 (Y 0, Z +-6,05, V3.8c gemessen)
    f = f.cut(cq.Workplane("YZ").workplane(offset=-0.1).pushPoints(hp).circle(M2_CLEAR/2).extrude(5))
    f = f.cut(cq.Workplane("YZ").workplane(offset=4.0 - M2_HEAD_CB).pushPoints(hp).circle(4.2/2).extrude(20))   # Zugang von vorne (V3.6: 4,2 statt 4,6 -> Wand zum Lagersitz 0,9 mm; M2-Kopf 3,8)
    f = f.cut(cq.Workplane("YZ").workplane(offset=-0.1).circle(3.0).extrude(S.HORN_SCREW_HEAD[1] + 0.5))
    ip = [(s*6.0, 0) for s in (1, -1)]                                       # Einsaetze M3 fuer den Greifer
    f = f.cut(cq.Workplane("YZ").workplane(offset=FL_X1 - INSERT_DEPTH).pushPoints(ip).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH + 1))
    return f

FL_X1 = 5.5 + RBRG[2] + 0.1                # 12,6: Stirnflaeche des Zapfens
SH = FL_X1 + 3.0 - 4.0                     # Verschiebung des Greifers gegenueber V3.1 (Platte beginnt hinter der Scheibe)

# ---------------- Greifer (Glied 4)
G_SERVO = (26.0 + SH, -8.0, 14.0)          # Welle X, Welle Y, Servo-Unterseite Z
GRIP_X = 55.0 + SH
PAD = (45.0 + SH, 65.0 + SH, 10.0, 4.0)    # Backe X0, X1, Innenabstand/2, Dicke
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
    g = cq.Workplane("YZ").workplane(offset=FL_X1).circle(10.0).extrude(3.0)          # Anschraubscheibe am Rollflansch
    g = g.union(box(FL_X1 + 2.9, 40.0 + SH, -16.0, 16.0, *PL_Z))
    x0, x1, y0, y1 = _gs_body_box()
    g = g.cut(box(x0, x1, y0, y1, -20, 20))
    ears = [(G_SERVO[0] - S.SHAFT_X + s*S.EAR_HOLE_X, G_SERVO[1]) for s in (1, -1)]
    g = g.cut(cq.Workplane("XY").workplane(offset=PL_Z[0] - 1).pushPoints(ears).circle(0.9).extrude(5))
    # fester Finger
    a, b, gap, t = PAD
    g = g.union(box(35.0 + SH, b, gap, gap + t, *PAD_Z))
    g = g.union(box(35.0 + SH, a, gap - 2, gap + t, *PL_Z))
    # 2x M3x8 in die Einsaetze des Rollflanschs
    ip = [(s*6.0, 0) for s in (1, -1)]
    g = g.cut(cq.Workplane("YZ").workplane(offset=FL_X1 - 0.1).pushPoints(ip).circle(M3_CLEAR/2).extrude(4))
    g = g.cut(cq.Workplane("YZ").workplane(offset=FL_X1 + 1.0).pushPoints(ip).circle(M3_HEAD_D/2).extrude(8))
    g = g.intersect(box(FL_X1 - 1, PAD[1], -16.0, PAD[2] + PAD[3], PAD_Z[0], 15).edges("|Z").fillet(3.0))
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
