"""V3.8e Kamera am Handkoerper (Glied 3): innomaker U20CAM-1080P (UVC).
Platine 32,1 x 32,1 mm (gemessen), 4 Loecher D 2,5, innen zu innen 24,9 -> Lochbild 27,4 x 27,4 (gemessen 16.12.).
Objektivmasse und Steckerlage noch Annahme (wie vorher).
Die Kamera sitzt hinter dem Rollgelenk: sie nickt mit, rollt aber nicht mit. Blick nach vorn, um CAM_TILT nach unten geneigt,
sodass die Fingerspitzen am unteren Bildrand liegen. Koordinaten wie hand3 (Glied 3): X zur Greiferspitze, Y Nickachse."""
import math, cadquery as cq
from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir, gp_Vec
from params import *
from arm import box
import hand3 as h3

BOARD = 32.1
PITCHES = (24.9 + 2.5,)       # 27,4 (gemessen)
BOARD_T = 1.6
BACK = 6.0                  # Bauteile + ZHR-4-Stecker hinter der Platine
LENS_D, LENS_L = 16.0, 22.0 # M12-Halter + Objektiv (optische Laenge 22 mm laut Datenblatt Vorgaenger)
STANDOFF = 6.0
PLATE_T = 3.0
SEITE = +1                  # +1: oben auf dem Handkoerper (Z+), -1: unten
CAM_TILT = 8.0              # Grad nach unten (zur Greiferachse hin)
X_PLATE = 18.0              # Vorderseite der Halterplatte. V4: 24 mm weiter hinten (vorher 42), sonst stoesst das Objektiv beim Greifen an einen Koenig auf dem Nachbarfeld
FOOT = (15.2, 42.0)         # Fussplatte X-Bereich auf dem Handkoerper-Dach (V3.8e: Schrauben 3,5 nach vorn, 2,3 mm Rand)
FOOT_Y = 14.4
INSERTS = [(37.5, 8.5), (37.5, -8.5)]  # V4: vor der Platine; bei 22 lag die Platine ueber den Koepfen
#   # M3-Einsaetze von oben ins Handkoerper-Dach (Z 24); V3.8e: 22 statt 18,5, Schraubenkoepfe streiften bei 106-108 Grad Nicken den Unterarm
Z_TOP = h3.HZ[1]            # 24
Z_CAM = Z_TOP + 3.0 + BOARD/2 + 1.0       # Kameramitte ueber dem Dach

def _tilt():
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(X_PLATE, 0, SEITE*Z_CAM), gp_Dir(0, 1, 0)), math.radians(CAM_TILT)*SEITE)
    return t

def _mirror(w):
    return w if SEITE > 0 else w.mirror("XY")

def kamera_dummy():
    """Platine, Bauteile hinten, Objektiv vorn (Platzhalter)."""
    x0 = X_PLATE + STANDOFF
    b = box(x0, x0 + BOARD_T, -BOARD/2, BOARD/2, Z_CAM - BOARD/2, Z_CAM + BOARD/2)
    b = b.union(box(x0 - BACK + 0.0, x0, -12, 12, Z_CAM - 12, Z_CAM + 12))
    b = b.union(cq.Workplane("YZ").workplane(offset=x0 + BOARD_T).center(0, Z_CAM).circle(LENS_D/2).extrude(LENS_L))
    return _mirror(b).val().moved(cq.Location(_tilt()))

def kamera_halter():
    """Fussplatte auf dem Handkoerper (2x M3x8 in Einsaetze), senkrechte Platte mit Distanzhuelsen fuer M2."""
    foot = box(FOOT[0], 25.0, -FOOT_Y, FOOT_Y, Z_TOP, Z_TOP + PLATE_T).edges("|Z").fillet(3).union(box(FOOT[0], FOOT[1], -12.0, 12.0, Z_TOP, Z_TOP + PLATE_T).edges("|Z").fillet(3))   # vorn schmaler: Platz fuer den Schluessel der unteren M2-Schrauben
    plate = box(X_PLATE - PLATE_T, X_PLATE, -BOARD/2 - 2.0, BOARD/2 + 2.0, Z_TOP, Z_CAM + BOARD/2 + 2.0).edges("|X").fillet(3)
    gusset = (cq.Workplane("XZ").polyline([(X_PLATE + 3.6, Z_TOP + PLATE_T), (X_PLATE - 1.0, Z_TOP + PLATE_T),
                                           (X_PLATE - 1.0, Z_TOP + PLATE_T + 9), (X_PLATE + 0.5, Z_TOP + PLATE_T + 9)]).close().extrude(1.2, both=True))
    h = foot.union(gusset.translate((0, 13.2, 0))).union(gusset.translate((0, -13.2, 0)))
    # Platte und Distanzhuelsen werden mit der Kamera geneigt
    pts = [(sy*p/2, Z_CAM + sz*p/2) for p in PITCHES for sy in (1, -1) for sz in (1, -1)]
    so = None
    for y, z in pts:
        c = cq.Workplane("YZ").workplane(offset=X_PLATE).center(y + math.copysign(0.4, y), z + math.copysign(0.4, z - Z_CAM)).circle(2.9).extrude(STANDOFF)   # V4: zur Plattenecke hin versetzt, Wand 1,2 innen / 2,3 aussen
        yc, zc = y + math.copysign(0.4, y), z + math.copysign(0.4, z - Z_CAM)                    # Keil darunter: die Huelse beginnt beim Druck nicht in der Luft
        c = c.union(cq.Workplane("XZ").workplane(offset=-yc).polyline([(X_PLATE - 0.5, zc), (X_PLATE + STANDOFF, zc), (X_PLATE + STANDOFF, zc - 2.7), (X_PLATE - 0.5, zc - 2.7 - STANDOFF*1.25)]).close().extrude(1.3, both=True))
        so = c if so is None else so.union(c)
    tilted = plate.union(so)
    tilted = tilted.cut(cq.Workplane("YZ").workplane(offset=X_PLATE - PLATE_T - 1).pushPoints(pts).circle((M2_CLEAR - 0.4 + HOLE_COMP)/2).extrude(PLATE_T + STANDOFF + 2))
    tilted = tilted.cut(box(X_PLATE - PLATE_T - 1, X_PLATE + 1, -5, 5, Z_CAM - 14, Z_CAM - 4))        # Kabeldurchlass ZHR-4
    tilted = tilted.cut(cq.Workplane("YZ").workplane(offset=X_PLATE - PLATE_T - 1).pushPoints(pts).circle(2.45).extrude(1.6))              # Muttern 0,6 versenkt, dann fasst M2x12 ganz
    tilted = tilted.val().moved(cq.Location(_tilt()))
    h = h.union(cq.Workplane().add(tilted))
    h = h.cut(cq.Workplane("XY").workplane(offset=Z_TOP - 1).pushPoints(INSERTS).circle(M3_CLEAR/2).extrude(PLATE_T + 2))
    boh = cq.Workplane("YZ").workplane(offset=X_PLATE - PLATE_T - 1).pushPoints(pts).circle((M2_CLEAR - 0.4 + HOLE_COMP)/2).extrude(PLATE_T + STANDOFF + 2)
    boh = boh.union(cq.Workplane("YZ").workplane(offset=X_PLATE - PLATE_T - 1).pushPoints(pts).circle(2.45).extrude(1.6))
    h = h.cut(cq.Workplane().add(boh.val().moved(cq.Location(_tilt()))) if len(boh.vals()) == 1 else cq.Workplane().newObject([boh.combine().val().moved(cq.Location(_tilt()))]))   # Rippen und Keile duerfen die Schraubenloecher nicht verschliessen
    # Kopf M3x8 (ISO 4762) liegt oben auf der 3-mm-Fussplatte auf, Rippen beginnen erst hinter dem Kopf
    # alles unterhalb des Dachs abschneiden (der geneigte Fuss der Platte darf nicht in den Handkoerper ragen)
    h = h.intersect(box(-50, 150, -50, 50, Z_TOP, 200))
    return _mirror(h)

def hand_einsaetze():
    """Bohrungen fuer die Einsaetze im Handkoerper-Dach (werden in hand_koerper geschnitten)."""
    return _mirror(cq.Workplane("XY").workplane(offset=Z_TOP - INSERT_DEPTH + 0.5).pushPoints(INSERTS).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))
