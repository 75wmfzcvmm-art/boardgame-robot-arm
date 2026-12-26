"""Modell Feetech STS3032 (6 V, 20,6 g), V3.8b: Masse am echten Servo gemessen (13./14.12.2026) und mit dem
nachgebauten STEP-Modell 'Feetech STS2032 20g v7' (Fusion, von Tobias) abgeglichen.
Datenblatt: 32 x 12 x 27,5 mm, Verzahnung 25T / Aussen-D 4,95, Hornschraube M2,3x5.
Gemessen: Koerper 23,06 x 12,07, Gehaeuse 27,6 hoch, Laschen 1,4 dick, Laschenunterseite bis Oberkante Horn 12,33,
Hoehe mit Horn 33,0, 4 Laschenloecher D 2,25: laengs innen 25,75 (Mitte 28,0), quer aussen 9,5 (Mitte 7,25),
Rundhorn D 18: Scheibe 2,0 + schmale Nabe 2,25. Kabel kommt an der Wellenseite heraus.
Aus dem STEP-Modell: Welle 5,7 vom naechsten Ende, Kabelblock 6 x 4 mm, 3 mm vorstehend (+ Lasche 2 mm),
Mitte 7,5 ueber der Unterseite, Buckel D 9 / 1 mm.
Horn: gegenueberliegende Loecher innen 10,55, D 1,55 -> Lochkreis r 6,05.
Stecker steht 3 mm vor, Kabel 150 mm lang.
ANNAHMEN (noch nicht gemessen): Nabendurchmesser 7.
Servo-Koordinaten: x = Laenge, y = Breite, z = Hoehe, Welle bei (SHAFT_X, 0) in +z, Kabel am +x-Ende."""
import cadquery as cq

BODY_L, BODY_W, BODY_H = 23.2, 12.1, 27.6      # Laenge nach Datenblatt (gemessen 23,06 -> etwas Luft)
HORN_TOP = 33.0                                 # Oberkante Horn (gemessen)
EAR_Z0 = HORN_TOP - 12.33                       # 20,67: Laschenunterseite (gemessen 12,33 bis Hornoberkante)
EAR_Z1 = EAR_Z0 + 1.4
EAR_L = 32.0
EAR_HOLE_X, EAR_HOLE_Y, EAR_HOLE_D = 14.0, 3.625, 2.25
EAR_HOLES = [(sx*EAR_HOLE_X, sy*EAR_HOLE_Y) for sx in (1, -1) for sy in (1, -1)]   # 4 Loecher (relativ Koerpermitte)
SHAFT_X = BODY_L/2 - 5.7                        # 5,9: Welle 5,7 vom Ende (STEP)
BOSS_R, BOSS_Z1 = 4.5, 28.75                    # Horn sitzt 1,15 ueber dem Gehaeuse
HUB_R, HUB_Z1 = 3.5, 31.0                       # schmale Nabe 2,25 (D Annahme)
HORN_R = 9.0                                    # Scheibe D 18, 2,0 dick
HORN_HOLE_R = (10.55 + 1.55)/2                  # 6,05: gemessen innen 10,55, Loch D 1,55 (M2-Gewinde)
HORN_HOLES = [(HORN_HOLE_R, 0.0), (-HORN_HOLE_R, 0.0)]
HORN_SCREW_HEAD = (5.0, 1.5)                    # Mittelschraube M2,3: Kopf-D, Hoehe ueber Horn
CABLE_Z = (5.5, 9.5)                            # Kabelblock am +x-Ende (Wellenseite), Hoehe ueber der Unterseite
CABLE_W = 6.0
PLUG_L = 3.0                                    # Stecker steht 3 mm vor (gemessen 14.12.)
MASS = 20.6

def solid():
    b = cq.Workplane("XY").box(BODY_L, BODY_W, BODY_H, centered=(True, True, False))
    b = b.union(cq.Workplane("XY").workplane(offset=EAR_Z0).box(EAR_L, BODY_W, EAR_Z1 - EAR_Z0, centered=(True, True, False)))
    b = b.cut(cq.Workplane("XY").pushPoints(EAR_HOLES).circle(EAR_HOLE_D/2).extrude(40))
    b = b.union(cq.Workplane("XY").workplane(offset=BODY_H).center(SHAFT_X, 0).circle(BOSS_R).extrude(BOSS_Z1 - BODY_H))
    b = b.union(cq.Workplane("XY").workplane(offset=BOSS_Z1).center(SHAFT_X, 0).circle(HUB_R).extrude(HUB_Z1 - BOSS_Z1))
    b = b.union(cq.Workplane("XY").workplane(offset=HUB_Z1).center(SHAFT_X, 0).circle(HORN_R).extrude(HORN_TOP - HUB_Z1))
    b = b.union(cq.Workplane("XY").workplane(offset=CABLE_Z[0]).center(BODY_L/2 + PLUG_L/2 - 0.01, 0)
                .rect(PLUG_L, CABLE_W).extrude(CABLE_Z[1] - CABLE_Z[0]))          # Kabelblock + Stecker (Freiraum)
    return b.val()

def kabel_austritt():
    """Mitte des Kabelaustritts am Steckerende (Servo-Koordinaten)."""
    return (BODY_L/2 + PLUG_L, 0.0, sum(CABLE_Z)/2)
