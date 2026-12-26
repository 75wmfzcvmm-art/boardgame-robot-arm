"""Teil 0: Basis (ersetzt Tobias' massive Basis). Hohles Gehaeuse, kopfueber gedruckt (Deckflaeche aufs Bett),
Basis-Servo STS3215 haengt mit 4x M2-Senkschrauben unter dem Deck, Bodendeckel mit 3 Laschen zum Festschrauben.
Masse aus Tobias' Datei uebernommen: Aussen-D 148,5, Drehteller-Lochbild 83 mm (Loecher 5,5).
Koordinaten wie params.py: Z = 0 Oberseite Drehteller, Drehteller 9 mm hoch."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
BOARD_Z = -45.0            # dieses Modul rechnet im alten System (Tisch = -60); gesamt.py verschiebt um OLD_Z
PLATE_T = 8.0
TT_PITCH = 81.35

TT_H = 8.9                    # Drehteller-Hoehe (gemessen 12.12.: 8,9 mm)
TT_W = 93.0                   # Drehteller-Breite (wie im CAD)
D_OUT = 148.5
WALL = 2.4
DECK_T = 3.0
Z_DECK = -TT_H                # Deck-Oberseite = Drehteller-Unterseite
Z_DECK_U = Z_DECK - DECK_T    # Deck-Unterseite = Servo-Gehaeuseoberseite (-12)
COVER_T = 3.0
Z_FLOOR = BOARD_Z - 15.0      # Tischebene (Brett 15 mm). V3.5: Basis 12 mm hoeher, Platz fuer die Stecker unter dem Servo
Z_SHELL_BOT = Z_FLOOR + COVER_T

SERVO_TOP = 15.9              # Servo-z der Anschraubflaeche (Hornseite, aus STEP)
HORN_FACE_Z = Z_DECK_U + (HORN_FACE - SERVO_TOP)     # -9,2

HORN_HOLE = 21.2              # V3.7b: Horn 20 + 0,6 Spiel (vorher 23,5, die M2-Senkungen liefen hinein)
CABLE_R = (21.0, 33.0)
CABLE_SECTORS = [(-35.0, 110.0), (125.0, 215.0)]
RIB_ANG = (30, 90, 150, 210, 270, 330)
RIB_H, RIB_T = 8.0, 2.0
BOSS_ANG = (60, 180, 300)     # Deckelschrauben und Laschen
BOSS_R, BOSS_D = 66.5, 9.0
TAB_R_HOLE, TAB_W, TAB_T = 82.0, 18.0, 8.0
TT_HOLES = [(sx*TT_PITCH/2, sy*TT_PITCH/2) for sx in (1, -1) for sy in (1, -1)]   # 11.12.: 81,35 gemessen; Zugang zur oberen Platte
TT_LOWER = [(TT_PITCH/2**0.5, 0.0), (0.0, TT_PITCH/2**0.5), (0.0, -TT_PITCH/2**0.5)]   # untere Platte, 45 Grad gedreht (3 von 4 Loechern)
TT_ACCESS = 7.0               # Zugangsloch fuer M3-Flachkopf (Kopf 5,7) und Inbus
BOARD_C = (-42.0, 0.0)        # Servo-Treiber, Lochbild 48 x 28 (wie Tobias' Datei)
BOARD_HOLES = [(BOARD_C[0] + dx, BOARD_C[1] + dy) for dx in (-14.0, 14.0) for dy in (-24.0, 24.0)]
STANDOFF_H = 6.0
JACK_D = 8.0                  # DC-Einbaubuchse 5,5 x 2,1 mit M8-Gewinde
JACK_POS = (140.0, -30.0)     # Winkel [Grad], Z
PORT = (195.0, -46.0, 22.0, 10.0)   # Kabeldurchlass (USB zum Laptop): Winkel, Z, Breite, Hoehe
SWITCH_POS = (162.0, -34.0)         # runder Wippschalter, Einbau-D 20 mm
SWITCH_D = 20.0

def servo_trsf():
    """Servo-x -> Welt +Y (Gehaeuse liegt zur -Y-Seite), Servo-y -> -X, Welle = Z-Achse."""
    t = gp_Trsf()
    zoff = Z_DECK_U - SERVO_TOP
    t.SetValues(0, -1, 0, 0,
                1,  0, 0, -SERVO_SHAFT_OFF,
                0,  0, 1, zoff)
    return t

def _servo_xy(sx, sy):
    return (-sy, sx - SERVO_SHAFT_OFF)

SERVO_M2 = [_servo_xy(x, y) for x, y in SERVO_MOUNT]

def _polar(r, a):
    return (r*math.cos(math.radians(a)), r*math.sin(math.radians(a)))

def _ring_sector(r0, r1, a0, a1, z0, h):
    """Bogenfenster mit runden Enden."""
    ann = cq.Workplane("XY").workplane(offset=z0).circle(r1).circle(r0).extrude(h)
    n = 24
    R = r1 + 10
    wedge = [(0, 0)] + [_polar(R, a0 + (a1 - a0)*i/n) for i in range(n + 1)]
    w = ann.intersect(cq.Workplane("XY").workplane(offset=z0 - 1).polyline(wedge).close().extrude(h + 2))
    rm, rr = (r0 + r1)/2, (r1 - r0)/2
    for a in (a0, a1):
        w = w.union(cq.Workplane("XY").workplane(offset=z0).center(*_polar(rm, a)).circle(rr).extrude(h))
    return w

def gehaeuse():
    H = Z_DECK - Z_SHELL_BOT
    g = cq.Workplane("XY").workplane(offset=Z_SHELL_BOT).circle(D_OUT/2).extrude(H)
    g = g.faces(">Z").edges().chamfer(1.5)
    g = g.cut(cq.Workplane("XY").workplane(offset=Z_SHELL_BOT - 1).circle(D_OUT/2 - WALL).extrude(Z_DECK_U - Z_SHELL_BOT + 1))
    # Rippen unter dem Deck
    for a in RIB_ANG:
        r0 = 38.0
        L = D_OUT/2 - WALL - r0 + 0.5
        c = _polar(r0 + L/2, a)
        g = g.union(cq.Workplane("XY").workplane(offset=Z_DECK_U - RIB_H).center(*c)
                    .rect(L, RIB_T).extrude(RIB_H + 0.1).rotate((c[0], c[1], 0), (c[0], c[1], 1), a))
    # Schraubdome fuer den Bodendeckel
    for a in BOSS_ANG:
        c = _polar(BOSS_R, a)
        g = g.union(cq.Workplane("XY").workplane(offset=Z_SHELL_BOT).center(*c).circle(BOSS_D/2).extrude(Z_DECK_U - Z_SHELL_BOT + 0.1))
        rr = D_OUT/2 - WALL + 0.5 - BOSS_R
        g = g.union(cq.Workplane("XY").workplane(offset=Z_SHELL_BOT).center(*_polar(BOSS_R + rr/2, a))
                    .rect(rr, 3.0).extrude(Z_DECK_U - Z_SHELL_BOT + 0.1)
                    .rotate((*_polar(BOSS_R + rr/2, a), 0), (*_polar(BOSS_R + rr/2, a), 1), a))
        g = g.cut(cq.Workplane("XY").workplane(offset=Z_SHELL_BOT - 0.01).center(*c).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))
    # V3.7c Drehteller-Befestigung (Lochbild 81,35, Loecher Ø4, beide Platten gleich):
    # untere Platte um 45 Grad gedreht: 3x M3x6 ISO 7380 von oben in Einsaetze (0, 90, 270 Grad; bei 180 liegt der Servo-Treiber darunter)
    for p in TT_LOWER:
        g = g.union(cq.Workplane("XY").workplane(offset=Z_DECK - 9.0).center(*p).circle(4.5).extrude(9.0 - DECK_T + 0.1))
        g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK - 7.0).center(*p).circle(INSERT_HOLE/2).extrude(7.1))
    # obere Platte: 4x M3x6 ISO 7380 von unten in Einsaetze der Grundplatte; Zugang durch diese Rohre (Arm auf J1 = 0 drehen, Bodendeckel ab)
    for p in TT_HOLES:
        g = g.union(cq.Workplane("XY").workplane(offset=Z_DECK - 14.0).center(*p).circle(5.5).extrude(14.0 - DECK_T + 0.1))
        g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK - 15.0).center(*p).circle(TT_ACCESS/2).extrude(16.0))
    # Tasche fuer die erhabene Mitte der Servo-Oberseite (bis Servo-z 17,0)
    g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK_U - 0.1).center(0, -22.1).rect(15.0, 26.6).extrude(1.3))
    # Horndurchgang
    g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK_U - 1).circle(HORN_HOLE/2).extrude(DECK_T + 2))
    # Servo: 4x M2-Senkschraube (DIN 965) von oben
    for p in SERVO_M2:
        g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK_U - 1).center(*p).circle((M2_CLEAR + HOLE_COMP)/2).extrude(DECK_T + 2))
        g = g.cut(cq.Workplane("XY").workplane(offset=Z_DECK - 1.0).center(*p).circle(1.2).workplane(offset=1.01).circle(2.1).loft())
    # Kabelfenster
    for a0, a1 in CABLE_SECTORS:
        g = g.cut(_ring_sector(*CABLE_R, a0, a1, Z_DECK_U - RIB_H - 1, RIB_H + DECK_T + 2))
    # Wanddurchbrueche hinten: DC-Buchse und Kabeldurchlass
    a, z = JACK_POS
    c = _polar(D_OUT/2, a)
    g = g.cut(cq.Workplane("XY").workplane(offset=z).center(0, 0).circle((JACK_D + HOLE_COMP)/2).extrude(20, both=True)
              .rotate((0, 0, z), (0, 1, z), 90).rotate((0, 0, 0), (0, 0, 1), a).translate((c[0], c[1], 0)))
    a, z, w, h = PORT
    c = _polar(D_OUT/2, a)
    port = (cq.Workplane("YZ").center(0, z).slot2D(w, h, 0).extrude(10, both=True)
            .rotate((0, 0, 0), (0, 0, 1), a).translate((c[0], c[1], 0)))
    g = g.cut(port)
    a, z = SWITCH_POS
    c = _polar(D_OUT/2, a)
    g = g.cut(cq.Workplane("XY").workplane(offset=z).circle((SWITCH_D + HOLE_COMP)/2).extrude(20, both=True)
              .rotate((0, 0, z), (0, 1, z), 90).rotate((0, 0, 0), (0, 0, 1), a).translate((c[0], c[1], 0)))
    return g

def deckel():
    d = cq.Workplane("XY").workplane(offset=Z_FLOOR).circle(D_OUT/2).extrude(COVER_T)
    for a in BOSS_ANG:
        c = _polar(BOSS_R, a)
        tc = _polar(TAB_R_HOLE, a)
        tab = (cq.Workplane("XY").workplane(offset=Z_FLOOR).center(*_polar((BOSS_R + TAB_R_HOLE)/2, a))
               .rect(TAB_R_HOLE - BOSS_R, TAB_W).extrude(COVER_T)
               .rotate((*_polar((BOSS_R + TAB_R_HOLE)/2, a), 0), (*_polar((BOSS_R + TAB_R_HOLE)/2, a), 1), a))
        d = d.union(tab).union(cq.Workplane("XY").workplane(offset=Z_FLOOR).center(*tc).circle(TAB_W/2).extrude(COVER_T))
        # Deckelschraube M3 Senkkopf (ISO 10642) von unten
        d = d.cut(cq.Workplane("XY").workplane(offset=Z_FLOOR - 1).center(*c).circle(M3_CLEAR/2).extrude(COVER_T + 2))
        d = d.cut(cq.Workplane("XY").workplane(offset=Z_FLOOR - 0.01).center(*c).circle(3.2).workplane(offset=1.71).circle(1.75).loft())
    d = d.edges("|Z").fillet(2.0)
    for a in BOSS_ANG:
        tc = _polar(TAB_R_HOLE, a)
        # V4: Laschen ausserhalb des Gehaeuses 8 mm dick (vorher 3 mm, bei laengerem Arm zu weich), Senkung fuer Holzschraube 4x20
        r0, r1 = D_OUT/2 + 0.6, TAB_R_HOLE
        dick = (cq.Workplane("XY").workplane(offset=Z_FLOOR).center((r0 + r1)/2, 0).rect(r1 - r0, TAB_W).extrude(TAB_T).union(cq.Workplane("XY").workplane(offset=Z_FLOOR).center(r1, 0).circle(TAB_W/2).extrude(TAB_T))
                .cut(cq.Workplane("XY").workplane(offset=Z_FLOOR + COVER_T).circle(r0).extrude(TAB_T)).rotate((0, 0, 0), (0, 0, 1), a))
        d = d.union(dick)
        d = d.cut(cq.Workplane("XY").workplane(offset=Z_FLOOR - 1).center(*tc).circle((4.5 + HOLE_COMP)/2).extrude(TAB_T + 2))
        d = d.cut(cq.Workplane(obj=cq.Solid.makeCone(2.3, 4.5, 2.21, cq.Vector(*tc, Z_FLOOR + TAB_T - 2.2))))
    # Freiraum fuer die Lagerbuchse unter dem Servo
    # Abstandshalter fuer den Servo-Treiber (M3-Einsatz)
    for p in BOARD_HOLES:
        d = d.union(cq.Workplane("XY").workplane(offset=Z_FLOOR + COVER_T - 0.1).center(*p).circle(4.5).extrude(STANDOFF_H + 0.1))
        d = d.cut(cq.Workplane("XY").workplane(offset=Z_FLOOR + COVER_T + STANDOFF_H - 6.6).center(*p).circle(INSERT_HOLE/2).extrude(6.7))
    return d

# V3.9b Adapterplatte T0-5: Waveshare Bus Servo Adapter (A) ist nur 42 x 33 mm, die Abstandshalter von T0-2 stehen 48 x 28.
# Langloecher 37 +- 2 mm (M2 mit Mutter), damit das Lochbild der Platine nicht exakt bekannt sein muss.
ADP_T, ADP_BOSS = 4.0, 2.5
BOARD_L, BOARD_W, BOARD_HX, BOARD_HY = 42.0, 33.0, 28.0, 37.0
ADP_Z = Z_FLOOR + COVER_T + STANDOFF_H

def treiberplatte():
    d = cq.Workplane("XY").workplane(offset=ADP_Z).center(*BOARD_C).rect(36.0, 56.0).extrude(ADP_T).edges("|Z").fillet(4.0)
    d = d.cut(cq.Workplane("XY").workplane(offset=ADP_Z - 1).center(*BOARD_C).rect(16.0, 26.0).extrude(ADP_T + 2).edges("|Z").fillet(3.0))
    for p in BOARD_HOLES:
        d = d.cut(cq.Workplane("XY").workplane(offset=ADP_Z - 1).center(*p).circle(1.75).extrude(ADP_T + 2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (BOARD_C[0] + sx*BOARD_HX/2, BOARD_C[1] + sy*(BOARD_HY/2 - 0.5))
            d = d.union(cq.Workplane("XY").workplane(offset=ADP_Z + ADP_T - 0.1).center(*c).slot2D(8.0, 6.0, 90).extrude(ADP_BOSS + 0.1))
            c2 = (BOARD_C[0] + sx*BOARD_HX/2, BOARD_C[1] + sy*(BOARD_HY/2 - 0.3))
            d = d.cut(cq.Workplane("XY").workplane(offset=ADP_Z - 1).center(*c2).slot2D(4.2, 2.5, 90).extrude(ADP_T + ADP_BOSS + 2))
    for p in BOARD_HOLES:      # Freiraum fuer den Schraubenkopf M3 (Kopf 5,5)
        d = d.cut(cq.Workplane("XY").workplane(offset=ADP_Z + ADP_T).center(*p).rect(12.0, 7.8).extrude(10))      # ganze Breite weg statt eines duennen Grats
    return d

# V3.5 Manschette (TPU 95A): wird wie ein Gummiring oben ueber das Basisgehaeuse gezogen und verdeckt
# Drehteller und Grundplattenkante von der Seite. Innen bleibt Luft zu allem, was sich dreht (Ecken der Grundplatte r 65,9).
MAN_FIT = 0.4                 # Untermass innen, haelt durch Dehnung
MAN_T = 1.6
MAN_TOP = 7.0                 # 1 mm unter der Oberseite der Grundplatte (darauf sitzen Haube und Deckel)
MAN_LIP_R = 68.6              # Innenrand der Lippe
MAN_DOWN = 12.0               # so weit greift sie ueber das Gehaeuse

def manschette():
    ri = D_OUT/2 - MAN_FIT
    ro = ri + MAN_T
    z0 = Z_DECK - MAN_DOWN
    pts = [(ri + 0.8, z0), (ri, z0 + 0.8), (ri, Z_DECK - 1.5), (ri - 1.5, Z_DECK), (ri - 1.5, MAN_TOP - 2.0),
           (MAN_LIP_R, MAN_TOP - 2.0 + (ri - 1.5 - MAN_LIP_R)*0.0), (MAN_LIP_R, MAN_TOP), (ro, MAN_TOP), (ro, z0)]
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))

def drehteller():
    """Platzhalter Drehteller 93 x 93 x 8,9 (gemessen 11.12.): zwei Bleche (angenommen 1,5 mm) mit Kugelring dazwischen,
    Loecher Ø4 auf 81,35 Lochbild. Untere Platte 45 Grad gedreht eingebaut (siehe TT_LOWER), obere wie die Grundplatte."""
    T = 1.5; h = TT_PITCH/2
    def blech(z0, rot):
        b = (cq.Workplane("XY").workplane(offset=z0).rect(TT_W, TT_W).extrude(T)
             .cut(cq.Workplane("XY").workplane(offset=z0 - 1).circle(33).extrude(T + 2))
             .cut(cq.Workplane("XY").workplane(offset=z0 - 1).pushPoints([(h, h), (-h, h), (h, -h), (-h, -h)]).circle(2.0).extrude(T + 2)))
        return b.rotate((0, 0, 0), (0, 0, 1), rot)
    ring = cq.Workplane("XY").workplane(offset=-TT_H + T).circle(43).circle(35).extrude(TT_H - 2*T)
    lo = blech(-TT_H, 45).union(ring)
    hi = blech(-T, 0)
    return lo.val(), hi.val()

if __name__ == "__main__":
    import arm
    g = gehaeuse(); d = deckel()
    print("Gehaeuse", round(g.val().Volume()/1000, 1), "cm3 | Deckel", round(d.val().Volume()/1000, 1), "cm3")
    sv = arm.servo_solid().moved(cq.Location(servo_trsf()))
    b = sv.BoundingBox(); print("Servo z", round(b.zmin, 2), round(b.zmax, 2), "xy", [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax)])
    for n, p in (("gehaeuse", g.val()), ("deckel", d.val())):
        print("Kollision Servo/", n, round(sv.intersect(p).Volume(), 2))
    print("Hornflaeche Z", HORN_FACE_Z)

# ---------------- V3.6: Brettanschlag (2x, auf die Grundplatte/den Tisch geschraubt)
def brettanschlag(seite=1):
    """L-Winkel an der Brettecke auf der Roboterseite. Das Brett wird einmal ausgerichtet (Feldkante 120 mm von der
    Basisachse), dann werden die Anschlaege angeschraubt; danach liegt das Brett immer gleich. 8 mm hoch (Brett 15)."""
    z0 = BOARD_Z - 15.0                   # Tisch
    x0 = BOARD_EDGE - 15.0 - 0.3          # Aussenkante Brettrahmen (Rahmen 15 mm, Modellannahme), 0,3 Luft
    y0 = 4*SQUARE + 15.0 + 0.3            # 235,3
    B, H, L = 18.0, 8.0, 50.0
    a = cq.Workplane("XY").box(B, L + B, H, centered=False).translate((x0 - B, y0 - L, z0))
    b = cq.Workplane("XY").box(L + B, B, H, centered=False).translate((x0 - B, y0, z0))
    w = a.union(b).edges("|Z").fillet(2.0)
    w = w.faces(">Z").edges().chamfer(0.8)
    w = w.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(x0, y0).circle(1.5).extrude(H + 2))   # Freistich fuer die Brettecke
    pts = [(x0 - B/2, y0 - L + 12), (x0 - B/2, y0 + B/2), (x0 + L - 12, y0 + B/2)]
    w = w.cut(cq.Workplane("XY").workplane(offset=z0 - 1).pushPoints(pts).circle(2.3).extrude(H + 2))       # Holzschraube 4 mm
    w = w.cut(cq.Workplane("XY").add([cq.Solid.makeCone(2.3, 4.3, 2.01, cq.Vector(x, y, z0 + H - 2.0)) for x, y in pts]))   # Senkung 90 Grad
    return w if seite > 0 else w.mirror("XZ")
