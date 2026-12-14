"""Modell Feetech STS3032 (6 V, 20,6 g), V3.8: Masse am echten Servo gemessen (Messschieber, 13.12.2026).
Datenblatt: 32 x 12 x 27,5 mm, Verzahnung 25T / Aussen-D 4,95, Hornschraube M2,3x5.
Gemessen: Koerper 23,06 x 12,07, Gehaeuse 27,6 hoch, Laschen 21,0..22,4 (1,4 dick), Laschenloecher D 2,25,
innen zu innen 25,75 -> Mitte zu Mitte 28,0, Welle 6,0 vom naechsten Ende, Hoehe mit Horn 33,0,
Rundhorn D 18: Scheibe 2,0 + schmale Nabe 2,25.
ANNAHMEN (noch nicht gemessen): Lochbild im Horn (2 Loecher r = 7), Nabendurchmesser 7, Buckel D 7.
Servo-Koordinaten: x = Laenge, y = Breite, z = Hoehe, Welle bei (SHAFT_X, 0) in +z."""
import cadquery as cq

BODY_L, BODY_W, BODY_H = 23.2, 12.1, 27.6      # Laenge nach Datenblatt (gemessen 23,06 -> etwas Luft)
EAR_L, EAR_Z0, EAR_Z1 = 32.0, 21.0, 22.4
EAR_HOLE_X, EAR_HOLE_D = 14.0, 2.25
SHAFT_X = 5.6                                   # 11,6 - 6,0 (gemessen)
BOSS_R, BOSS_Z1 = 3.5, 28.75                    # Horn sitzt 1,15 ueber dem Gehaeuse (33,0 - 4,25 - 27,6)
HUB_R, HUB_Z1 = 3.5, 31.0                       # schmale Nabe 2,25 (D Annahme)
HORN_R, HORN_TOP = 9.0, 33.0                    # Scheibe D 18, 2,0 dick
HORN_HOLES = [(7.0, 0.0), (-7.0, 0.0)]          # Annahme: 2 Loecher fuer M2-Schrauben, r = 7
HORN_SCREW_HEAD = (5.0, 1.5)                    # Mittelschraube M2,3: Kopf-D, Hoehe ueber Horn
MASS = 20.6

def solid():
    b = cq.Workplane("XY").box(BODY_L, BODY_W, BODY_H, centered=(True, True, False))
    b = b.union(cq.Workplane("XY").workplane(offset=EAR_Z0).box(EAR_L, BODY_W, EAR_Z1 - EAR_Z0, centered=(True, True, False)))
    b = b.cut(cq.Workplane("XY").pushPoints([(EAR_HOLE_X, 0), (-EAR_HOLE_X, 0)]).circle(EAR_HOLE_D/2).extrude(40))
    b = b.union(cq.Workplane("XY").workplane(offset=BODY_H).center(SHAFT_X, 0).circle(BOSS_R).extrude(BOSS_Z1 - BODY_H))
    b = b.union(cq.Workplane("XY").workplane(offset=BOSS_Z1).center(SHAFT_X, 0).circle(HUB_R).extrude(HUB_Z1 - BOSS_Z1))
    b = b.union(cq.Workplane("XY").workplane(offset=HUB_Z1).center(SHAFT_X, 0).circle(HORN_R).extrude(HORN_TOP - HUB_Z1))
    return b.val()
