"""Platzhalter-Modell Feetech STS3032 (6 V, 20,6 g). Aussenmasse nach Datenblatt (Switch Science:
32 x 12 x 27,5 mm mit Laschen; RobotShop: 23,2 x 12,1 x 28,5 mm). Wellenposition, Laschenbohrungen und
Horn-Lochbild sind ANNAHMEN und muessen mit der STP-Datei des Herstellers abgeglichen werden.
Servo-Koordinaten: x = Laenge, y = Breite, z = Hoehe, Welle bei (SHAFT_X, 0) in +z."""
import cadquery as cq

BODY_L, BODY_W, BODY_H = 23.2, 12.1, 22.5
EAR_L, EAR_Z0, EAR_Z1 = 32.0, 15.5, 18.0
EAR_HOLE_X, EAR_HOLE_D = 13.9, 2.2          # Annahme
SHAFT_X = 5.6                               # Annahme
BOSS_R, BOSS_Z1 = 5.5, 24.0
HORN_R, HORN_TOP = 10.0, 27.5               # Rundhorn (Annahme Durchmesser 20)
HORN_HOLES = [(7.0, 0.0), (-7.0, 0.0)]      # Annahme: 2 Loecher fuer M2-Schrauben, r = 7
HORN_SCREW_HEAD = (5.0, 1.5)                # mittlere Schraube M2,3: Kopf-D, Hoehe ueber Horn
MASS = 20.6

def solid():
    b = cq.Workplane("XY").box(BODY_L, BODY_W, BODY_H, centered=(True, True, False))
    b = b.union(cq.Workplane("XY").workplane(offset=EAR_Z0).box(EAR_L, BODY_W, EAR_Z1 - EAR_Z0, centered=(True, True, False)))
    b = b.cut(cq.Workplane("XY").pushPoints([(EAR_HOLE_X, 0), (-EAR_HOLE_X, 0)]).circle(EAR_HOLE_D/2).extrude(30))
    b = b.union(cq.Workplane("XY").workplane(offset=BODY_H).center(SHAFT_X, 0).circle(BOSS_R).extrude(BOSS_Z1 - BODY_H))
    b = b.union(cq.Workplane("XY").workplane(offset=BOSS_Z1).center(SHAFT_X, 0).circle(HORN_R).extrude(HORN_TOP - BOSS_Z1))
    return b.val()
