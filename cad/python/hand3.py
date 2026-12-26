"""V4: Hand sitzt einseitig auf dem Horn des STS3215 (Servo 6), Lagerzinke, Stift und 608 entfallen.
Hand (Glied 3, Nickachse = Ursprung) und Greifer (Glied 4, Rollhorn = Ursprung), beide mit STS3032.
Glied 3: X zur Greiferspitze, Y = Nickachse. Glied 4: dreht um X von Glied 3."""
import cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from arm import box, cyl_y, holes_y
import sts3032 as S

def trsf(rows):
    t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t

# ---------------- Hand
Y_H6 = -HORN_FACE                          # Hornflaeche Servo 6 (Y -18,7)
CB_X = (16.0, 21.5)                        # Quersteg (Nase des Unterarms r 14,9)
CB_Y1 = 12.0                               # Quersteg endet hier (V4)
R_BOT = 22.0                               # Unterseite Rollservo
R_PLATE = (R_BOT + S.EAR_Z0 - 4.0, R_BOT + S.EAR_Z0)   # V3.8: 39,0 .. 43,0
X_ROLL = R_BOT + S.HORN_TOP                # V3.8: 55,0 = Ursprung Glied 4
HZ = (-12.5, 24.0)                         # Hoehe des Handkoerpers (Rollservo liegt bei Z -6 .. 17,2)

def roll_trsf():
    """STS3032 Rollen: z -> +X, y -> +Y, x -> -Z (Welle auf der X-Achse)."""
    return trsf([(0, 0, 1, R_BOT), (0, 1, 0, 0), (-1, 0, 0, S.SHAFT_X)])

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

