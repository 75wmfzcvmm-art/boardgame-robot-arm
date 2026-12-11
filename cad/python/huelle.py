"""Teil 5: Huelle der Schulter. Haube ueber Servo/Riemen und zwei Wangendeckel."""
import cadquery as cq
from params import *
import teil1_schulter as t1

W = 2.0   # Wandstaerke
HAUBE_SX = -44.0   # Haubenschrauben (Einsaetze in T1-1)
HAUBE_R = 70.0     # V3.6: Aussenradius der runden Haube um die Drehachse

def _rund(w, rz=8.0, rt=4.0):
    """Schneidet ein Teil auf seine gerundete Huellform zu (senkrechte Kanten rz, obere Kanten rt)."""
    b = w.val().BoundingBox()
    env = (cq.Workplane("XY").box(b.xlen, b.ylen, b.zlen, centered=False).translate((b.xmin, b.ymin, b.zmin))
           .edges("|Z").fillet(rz).faces(">Z").edges().fillet(rt))
    return w.intersect(env)

def haube():
    zt0, zt1 = 40.6, 40.6 + W          # Deckel ueber dem Servohalter (Oberkante 40)
    x_back = SERVO_XP - 24.0
    top_mid = cq.Workplane("XY").box(-1 - x_back, 2*(GAP/2 - 0.4), W, centered=False).translate((x_back, -(GAP/2-0.4), zt0))
    top_rear = cq.Workplane("XY").box(-41 - x_back, PLATE, W, centered=False).translate((x_back, -PLATE/2, zt0))
    back = cq.Workplane("XY").box(W, PLATE, zt1 - PLATE_T, centered=False).translate((x_back, -PLATE/2, PLATE_T))
    sides = None
    for s in (1, -1):
        sw = cq.Workplane("XY").box(-41 - x_back, W, zt1 - PLATE_T, centered=False).translate((x_back, s*PLATE/2 - (W if s > 0 else 0), PLATE_T))
        # V3.6: Saeule Ø8 vom Deckel bis auf die Grundplatte, Schraube M3x35 von oben (vorher: Lasche unten am 2-mm-Steg,
        # Schraube nur durch ein halb angeschnittenes Loch im Deckel erreichbar)
        col = cq.Workplane("XY").workplane(offset=PLATE_T).center(HAUBE_SX, s*36).circle(4.0).extrude(zt1 - PLATE_T)
        part = sw.union(col)
        sides = part if sides is None else sides.union(part)
    h = top_mid.union(top_rear).union(back).union(sides)
    # Oeffnung fuer den Riemen
    # V3.6: Oeffnung bis an den Rand von top_mid (vorher blieb ein 0,6-mm-Steg bei Y -29,6..-29 stehen)
    h = h.cut(cq.Workplane("XY").box(52, 16.7, 10, centered=False).translate((-53, -29.7, zt0 - 2)))
    # Befestigung: M3 in Gewindeeinsaetze der Grundplatte
    hp = [(HAUBE_SX, 36), (HAUBE_SX, -36)]
    h = h.cut(cq.Workplane("XY").workplane(offset=PLATE_T - 1).pushPoints(hp).circle(M3_CLEAR/2).extrude(zt1 - PLATE_T + 2))
    h = h.cut(cq.Workplane("XY").workplane(offset=zt1 - 3.2).pushPoints(hp).circle(6.0/2).extrude(5))      # Kopf ISO 4762 M3 (Ø5,5) versenkt
    # V3.6: runde Rueckseite: Umriss auf einen Kreis um die Drehachse (r 70, wie die Basis), statt Rechteck mit Ecken
    ring = (cq.Workplane("XY").workplane(offset=PLATE_T).circle(HAUBE_R).circle(HAUBE_R - W).extrude(zt1 - PLATE_T)
            .intersect(cq.Workplane("XY").box(-41 - x_back + 1, PLATE, zt1 - PLATE_T, centered=False).translate((x_back - 1, -PLATE/2, PLATE_T))))
    h = h.union(ring)
    env = (cq.Workplane("XY").workplane(offset=PLATE_T).circle(HAUBE_R).extrude(zt1 - PLATE_T).faces(">Z").edges().fillet(4.0))
    return h.intersect(env)

def wangendeckel(seite):
    hull = t1.wange_profil()
    y_in = GAP/2 + CHEEK_T
    d = cq.Workplane("XZ").polyline(hull).close().extrude(-W).translate((0, y_in, 0))
    pts = t1.COVER_PTS
    d = d.cut(cq.Workplane("XZ").workplane(offset=-y_in + 1).pushPoints(pts).circle(M3_CLEAR/2).extrude(-W - 2))
    if seite > 0:
        x0, x1 = t1.t_conn_x()
        d = d.cut(cq.Workplane("XZ").workplane(offset=-y_in + 1).center((x0+x1)/2, PLATE_T + 6).rect(x1 - x0, 14).extrude(-W - 2))
    if seite < 0:
        d = d.mirror("XZ")
    return d


def abdeckung_vorne():
    """Abdeckung ueber dem vorderen Schulterservo (unter dem Zahnkranz bleibt der Deckel offen)."""
    zt0 = 40.6
    xf = SERVO2_XP + 37.4 + SLOT_BACK + 1.0          # Vorderwand vor dem verstellten Halter
    top = cq.Workplane("XY").box(xf + W - 28, 2*(GAP/2 - 0.4), W, centered=False).translate((28, -(GAP/2 - 0.4), zt0))
    front = cq.Workplane("XY").box(W, 2*(GAP/2 + CHEEK_T), zt0 + W - PLATE_T, centered=False).translate((xf, -(GAP/2 + CHEEK_T), PLATE_T))
    c = top.union(front)
    for x, y in t1.FRONT_COVER_PTS:
        tab = cq.Workplane("XY").box(xf - (x - 4), 8, 3, centered=False).translate((x - 4, y - 4, PLATE_T))   # V3.6: 8 breit (vorher 4: nur 0,3 mm neben M3)
        c = c.union(tab)
        c = c.cut(cq.Workplane("XY").workplane(offset=PLATE_T - 1).center(x, y).circle(M3_CLEAR/2).extrude(5))
    return _rund(c)

