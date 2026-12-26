"""Version 3: Doppelter Ellbogen (2x STS3215 koaxial), Unterarm mit Drehachse (STS3215 + Lager 6806),
Unterarm-Vorderteil mit Aufnahme fuer den Nickservo (STS3032).
Glied 2 (Unterarm hinten): Ursprung Ellbogenachse, X entlang Unterarm.
Glied 2b (Unterarm vorne): dreht um die X-Achse von Glied 2."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from params import center_distance, pd
from arm import (box, cyl_y, holes_y, horn_pts, hex_pocket_y, halter, Y_HORNFACE, Y_CASETOP, Y_CASEBOT,
                 Y_PLATE_OUT, Y_PRONG_IN_H, Y_PRONG_OUT_H, GAP_ROT, PRONG_T)
import sts3032 as S

def trsf(rows):
    t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t

# ---------------- Hilfen fuer Verkleidungsformen
def section(x, yc, zc, w, h, r):
    """Abgerundetes Rechteck (oder Kreis, wenn r >= min(w,h)/2) in der Ebene X = x."""
    sk = cq.Sketch().circle(w/2) if r >= min(w, h)/2 - 1e-6 else cq.Sketch().rect(w, h).vertices().fillet(r)
    return sk.moved(cq.Location(cq.Vector(yc, zc, x)))

def _blend(secs, n=6):
    """Zwischenquerschnitte mit weichem Uebergang (smoothstep), damit der Loft nicht ueberschwingt."""
    out = [secs[0]]
    for a, b in zip(secs[:-1], secs[1:]):
        for k in range(1, n + 1):
            t = k/n; u = t*t*(3 - 2*t)
            out.append(tuple(a[i] + (b[i] - a[i])*(t if i == 0 else u) for i in range(6)))
    return out

def loft(secs, smooth=True):
    """Abschnittsweise geloftet und vereinigt (robuster als ein einziger Loft ueber alle Querschnitte)."""
    out = None
    for a, b in zip(secs[:-1], secs[1:]):
        ss = _blend([a, b]) if smooth else [a, b]
        part = cq.Workplane("YZ").placeSketch(*[section(*q) for q in ss]).loft(ruled=True)
        out = part if out is None else out.union(part)
    return out

def inset(secs, t):
    return [(x, yc, zc, w - 2*t, h - 2*t, max(r - t, 0.5)) for x, yc, zc, w, h, r in secs]

def cheek_xz(R, xs, z0, z1, y0, y1):
    """Konvexe Huelle aus Kreis R um die Achse und der Strecke X = xs, Z z0..z1; Dicke y0..y1."""
    def tang(px, pz, up):
        d = math.hypot(px, pz); phi = math.atan2(pz, px); a = math.acos(R/d)
        ang = phi + a if up else phi - a
        return ang, (R*math.cos(ang), R*math.sin(ang))
    au, tu = tang(xs, z1, True); al, tl = tang(xs, z0, False)
    am = (au + al + 2*math.pi)/2
    w = (cq.Workplane("XZ").workplane(offset=-y0).moveTo(*tl).lineTo(xs, z0).lineTo(xs, z1).lineTo(*tu)
         .threePointArc((R*math.cos(am), R*math.sin(am)), tl).close())
    return w.extrude(-(y1 - y0))

def rounded_box(x0, x1, y0, y1, z0, z1, r, axis="|Y"):
    return box(x0, x1, y0, y1, z0, z1).edges(axis).fillet(r)

# ---------------- Ellbogen V3.2: Welle 8 h6 in 2x 608 (wie Schulter), Antrieb ueber zwei GT2-Riemen 40:60
# Servo A (links, Horn -Y) und Servo B (rechts, Horn +Y) sitzen hinten im Oberarm, je ein eigener Riemen.
import teil1_schulter as _t1
Z_E_SMALL, Z_E_BIG = 40, 60                  # Untersetzung 1:1,5
BELT_A, BELT_B = 200.0, 320.0                # geschlossene GT2-Riemen 10 mm (100 / 160 Zaehne)
XA = -center_distance(BELT_A, pd(Z_E_BIG), pd(Z_E_SMALL))    # -54,6 (relativ zur Ellbogenachse)
XB = -center_distance(BELT_B, pd(Z_E_BIG), pd(Z_E_SMALL))    # -109,8
YOFF = 0.0                                   # Unterarm liegt jetzt in der Oberarmebene
Y_SPLIT = 0.0
assert abs(YOFF - ARM_YOFF) < 1e-6
W_IN, W_OUT = 16.4, 20.4                     # Seitenwaende (Servo-Gehaeuseoberseite liegt an W_IN)
HEAD_Z = 22.5                                # halbe Hoehe, Radius vorne (Faltung 157 Grad: Freigang zur Unterarmhaube)
TOP_T = 2.0
SC_Y0 = W_OUT + 0.7                           # 21,1: Scheiben beginnen (Nabe 3 mm ab Hornflaeche 18,1)
SC_Y1 = SC_Y0 + 2*FLANGE_T + TEETH_W           # 33,5: Scheiben enden
COV_IN, COV_OUT = SC_Y1 + 0.8, SC_Y1 + 2.8     # 34,3 / 36,3: Riemenabdeckung
CHEEK_IN = COV_OUT + 0.8                     # 37,1
CHEEK_OUT = CHEEK_IN + PRONG_T               # 42,1
HEAD_BACK = 150.0                            # Kopf (mit Abdeckungen) ab xj - 150
NECK = 175.0                                 # Uebergang von der Oberarmschale ab xj - 175
SOCK = (190.0, 152.0)                        # Rohraufnahme von xj-190 bis xj-152
SHELL_SEC = (-18.4, 18.4, 18.8, 8.0)
COV_FRONT = 24.0                             # Abdeckungen enden bei xj - 24
SHAFT_E = 80.0                               # Welle Ø8 h6 x 80

def servo_a_trsf(xj):
    import arm as _a
    return _a.joint_servo_trsf(xj + XA)

def servo_b_trsf(xj):
    """Wie A, aber um die X-Achse gedreht: Horn zeigt nach +Y."""
    return trsf([(1, 0, 0, xj + XB - SERVO_SHAFT_OFF), (0, 0, 1, -Z_MID), (0, -1, 0, 0)])

def e2_trsf(xj):  return servo_b_trsf(xj)      # Kompatibilitaet

def _scheibe40(xj, s):
    """Servoscheibe 40 Z (gleiches Teil wie an der Schulter), s = -1 links (A), +1 rechts (B)."""
    sk, H = _t1.scheibe_klein()
    x = xj + (XA if s < 0 else XB)
    t = gp_Trsf()
    # lokal Z (Achse) -> Welt s*Y, Start auf der Hornflaeche |Y| 18,1
    t.SetValues(1, 0, 0, x, 0, 0, s, s*(HORN_FACE - SERVO_CASE_TOP + W_IN), 0, -s, 0, 0)
    return sk.val().moved(cq.Location(t))

def kopf_outer(xj):
    sy0, sy1, sh, sr = SHELL_SEC
    l = loft([(xj - NECK, 0, 0, sy1 - sy0, 2*sh, sr), (xj - HEAD_BACK, 0, 0, 2*COV_OUT, 2*HEAD_Z, 8.0)])
    core = box(xj - HEAD_BACK - 0.01, xj, -W_OUT, W_OUT, -HEAD_Z, HEAD_Z).union(cyl_y(xj, 0, HEAD_Z, -W_OUT, W_OUT))
    return l.union(core)

def ellbogenkopf(xj, half=None):
    """Tragender Kopf (Glied 1): Waende, Lager, Servoaufnahme, Rohraufnahme. half 'l' (Y<0) / 'r'."""
    sy0, sy1, sh, sr = SHELL_SEC
    # Huelle: Uebergang + Kernkasten
    lo = loft([(xj - NECK, 0, 0, sy1 - sy0, 2*sh, sr), (xj - HEAD_BACK, 0, 0, 2*COV_OUT, 2*HEAD_Z, 8.0)])
    li = loft([(xj - NECK - 0.5, 0, 0, sy1 - sy0 - 3.2, 2*sh - 3.2, sr - 1.6), (xj - HEAD_BACK + 0.01, 0, 0, 2*COV_IN, 2*(HEAD_Z - TOP_T), 6.4)])
    h = lo.cut(li)
    core = box(xj - HEAD_BACK - 0.5, xj, -W_OUT, W_OUT, -HEAD_Z, HEAD_Z).union(cyl_y(xj, 0, HEAD_Z, -W_OUT, W_OUT))
    cav = box(xj - HEAD_BACK - 1, xj, -W_IN, W_IN, -HEAD_Z + TOP_T, HEAD_Z - TOP_T).union(cyl_y(xj, 0, HEAD_Z - TOP_T, -W_IN, W_IN))
    h = h.union(core.cut(cav))
    # Lagerbuchsen 608 an der Ellbogenachse (nach innen), Sitz von aussen, Bord innen
    for sg in (-1, 1):
        a, b = sorted((sg*(BEARING[2] + W_IN - 3.5 - 0.5), sg*W_IN)); h = h.union(cyl_y(xj, 0, 15.0, a, b))
        a, b = sorted((sg*(W_OUT - BEARING[2]), sg*(W_OUT + 0.1))); h = h.cut(cyl_y(xj, 0, BEARING_PRESS/2, a, b))
        a, b = sorted((sg*(W_OUT - BEARING[2] + 0.01), sg*(W_OUT - BEARING[2] - 2))); h = h.cut(cyl_y(xj, 0, BEARING_LIP_D/2, a, b))
    # Servos: Hornoeffnung + M2 als Langloch (+-1,5 mm in X) zum Spannen der Riemen
    for sg, xs in ((-1, XA), (1, XB)):
        x = xj + xs
        a, b = sorted((sg*(W_IN - 1), sg*(W_OUT + 1)))
        h = h.cut(cyl_y(x, 0, HORN_D/2 + 0.6, a, b))                         # V3.7b: 0,6 statt 1,25 Spiel
        mp = [(x + xm - SERVO_SHAFT_OFF, ym) for xm, ym in SERVO_MOUNT]
        for px, pz in mp:
            h = h.cut(box(px - 1.5, px + 1.5, a, b, pz - M2_CLEAR/2, pz + M2_CLEAR/2))
            h = h.cut(cyl_y(px - 1.5, pz, M2_CLEAR/2, a, b)).cut(cyl_y(px + 1.5, pz, M2_CLEAR/2, a, b))
            if abs(px - x) < 10:   # V3.7b: Langloch am Horn lief fast in die Hornoeffnung (Steg 0 bis 0,5 mm): sauber verbinden
                h = h.cut(box(min(px, x), max(px, x), a, b, pz - M2_CLEAR/2, pz + M2_CLEAR/2))
        # Anschlagrippen an beiden Gehaeuseenden
        for xr in (x - SERVO_SHAFT_OFF - SERVO_X/2 - 3.2, x - SERVO_SHAFT_OFF + SERVO_X/2 + 0.2):
            for zs in (1, -1):
                h = h.union(box(xr, xr + 3, -W_IN, W_IN, *sorted((zs*(SERVO_Y/2 + 0.3), zs*(HEAD_Z - 1)))))
    # V3.7b: Taschen fuer die Servo-Unterseiten. Innenweite 2*W_IN = 32,8, Gehaeuse 33,1 lang; unten stehen dazu Lagerbuckel
    # (Ø20 unter der Welle) und ein Polster (12,6 x 18,4) rund 1,9 mm vor. Vorher drueckte jeder Servo bis 2,5 mm in die Gegenwand.
    for sg, xs in ((1, XA), (-1, XB)):            # A: Unterseite zeigt nach +Y (rechte Wand), B nach -Y (linke Wand)
        c = xj + xs - SERVO_SHAFT_OFF                # Gehaeusemitte (Servo-x = 0)
        a, b = sorted((sg*(W_IN - 0.1), sg*(W_IN + 0.7)))
        h = h.cut(box(c - SERVO_X/2 - 0.3, c + SERVO_X/2 + 0.3, a, b, -SERVO_Y/2 - 0.3, SERVO_Y/2 + 0.3))
        a, b = sorted((sg*(W_IN - 0.1), sg*(W_IN + 2.5)))
        h = h.cut(cyl_y(c + SERVO_SHAFT_OFF, 0, 10.4, a, b))
        h = h.cut(box(c - 17.7, c - 4.5, a, b, -9.5, 9.5))
    # Rohraufnahme (reicht nach hinten in die Oberarmschale), Stege oben/unten
    xs0, xs1 = xj - SOCK[0], xj - SOCK[1]
    sock = box(xs0, xs1, -12.5, 12.5, -12.5, 12.5)
    sock = sock.union(box(xs0 + 15, xs1, -2.5, 2.5, -HEAD_Z + 1, HEAD_Z - 1).intersect(kopf_outer(xj)))
    h = h.union(sock)
    h = h.cut(box(xs0 - 1, xs1 - 2, -7.5, 7.5, -7.5, 7.5).cut(box(xj - 170, xj - 160, -10, 10, -12, 12)))   # Kabelkanal
    xs_a = xj - 183.0                              # V3.2c: Einsaetze fuer die Traegerschalen (seitlich, Z +-7)
    for sg in (-1, 1):
        y0, y1 = sorted((sg*12.5, sg*(12.5 - INSERT_DEPTH)))
        h = h.cut(holes_y([(xs_a, 7.0), (xs_a, -7.0)], INSERT_HOLE, y0 - 0.01, y1 + 0.01))
    # Verbindung der Haelften: Bosse bei Z = 0 zwischen den Servos und vorne, M3x25 von rechts
    pts = [(xj - 30.0, 0.0), (xj + XA - SERVO_SHAFT_OFF - SERVO_X/2 - 4.9, 0.0), (xj - 165.0, 8.0), (xj - 165.0, -8.0)]   # V3.7b: Z 9,5 -> 8 (Senkung brach oben aus)
    boss = holes_y(pts[:2], 8.0, -W_IN - 0.5, W_IN + 0.5)
    h = h.union(boss)
    h = h.cut(holes_y(pts, INSERT_HOLE, -INSERT_DEPTH, 0.01))
    h = h.cut(holes_y(pts, 3.2, -INSERT_DEPTH - 3, 0.01))                       # Vorbohrung hinter dem Einsatz
    h = h.cut(holes_y(pts, M3_CLEAR, -0.01, W_OUT + 1))
    h = h.cut(holes_y(pts[:2], M3_HEAD_D, W_OUT - M3_HEAD_CB, W_OUT + 1))
    h = h.cut(holes_y(pts[2:], M3_HEAD_D, 12.5 - M3_HEAD_CB, 40))
    # Abdeckungs-Stuetzen (ST2,2 x 16) an den Waenden, bei Z = 0 frei von Riemen und Scheiben
    for sg in (-1, 1):
        for x in COVER_X(xj, sg):
            a, b = sorted((sg*(W_OUT - 0.5), sg*COV_IN))
            h = h.union(cyl_y(x, 0, 3.5, a, b)).cut(cyl_y(x, 0, 0.9, a, b + sg*1))
    h = h.cut(kabelwege_kopf(xj))
    if half == "l": h = h.intersect(box(xj - 260, xj + 50, -60, 0, -60, 60))
    if half == "r": h = h.intersect(box(xj - 260, xj + 50, 0, 60, -60, 60))
    return h

# ---------------- V3.5 Kabelwege im Ellbogenkopf
PLUG_A_X = XA - SERVO_SHAFT_OFF - 1.6        # Steckerbuchsen Servo A (zeigen nach +Y)
PLUG_B_X = XB - SERVO_SHAFT_OFF - 1.6        # Steckerbuchsen Servo B (zeigen nach -Y)
CH_Z = (15.5, HEAD_Z - TOP_T)                # Kabelkanal oben ueber den Servos
FRONT_WIN = (-37.0, -25.0, 5.5, 13.5)        # rechte Wand vor Servo A: X0, X1, Z0, Z1 (relativ zu xj), 2 Kabel nebeneinander
TOP_EXIT = (-34.0, -21.0)                    # Austritt oben (X relativ zu xj)

def kabelwege_kopf(xj):
    c = box(xj + PLUG_A_X - 5, xj + PLUG_A_X + 5, W_IN - 1, W_OUT + 1, -11, 11)                # Stecker A durch die rechte Wand
    c = c.union(box(xj + PLUG_B_X - 6, xj + PLUG_B_X + 6, -W_OUT - 1, -W_IN + 1, -11, CH_Z[1]))   # Stecker B + Rueckweg nach oben
    x0, x1, z0, z1 = FRONT_WIN
    c = c.union(box(xj + x0, xj + x1, W_IN - 1, W_OUT + 1, z0, z1))                         # Rueckweg A in den Kopf
    for xs in (XA, XB):                                                                       # Kerben in den Anschlagrippen
        x = xj + xs - SERVO_SHAFT_OFF
        for xr in (x - SERVO_X/2 - 3.2, x + SERVO_X/2 + 0.2):
            c = c.union(box(xr - 0.1, xr + 3.1, -6.0, 6.0, *CH_Z))
    c = c.union(box(xj - 171, xj - 159, -6.0, 6.0, -5.0, 5.0))                                # Kanal zwischen den Schraubendomen
    c = c.union(box(xj - 157, xj - 147, -7.5, 7.5, -7.5, CH_Z[1]))                            # Kanal -> Innenraum, Aufstieg
    c = c.union(box(xj + TOP_EXIT[0], xj + TOP_EXIT[1], -6.0, 6.0, CH_Z[1] - 1, HEAD_Z + 1).edges("|Z").fillet(2.5))   # Austritt oben
    return c

def COVER_X(xj, sg):
    return [xj - 28.0 if sg < 0 else xj - 36.0, xj - 85.0 if sg < 0 else xj - 80.0, xj - 140.0]   # links: zwischen Scheibe A und Ellbogenscheibe

def riemenabdeckung(xj, sg):
    """Seitliche Riemenabdeckung, vorne offen. sg = -1 links / +1 rechts."""
    x0, x1 = xj - HEAD_BACK, xj - COV_FRONT
    o = box(x0, x1, *sorted((sg*W_OUT, sg*COV_OUT)), -HEAD_Z, HEAD_Z)
    o = o.intersect(box(x0, x1, *sorted((sg*(W_OUT - 20), sg*COV_OUT)), -HEAD_Z, HEAD_Z).edges("|X").chamfer(6.0))   # V3.5: Fase statt R8, Aussenseite liegt auf dem Bett
    i = box(x0 - 1, x1 + 1, *sorted((sg*(W_OUT - 14), sg*COV_IN)), -HEAD_Z + 1.6, HEAD_Z - 1.6).edges("|X").fillet(6.4)
    c = o.cut(i)
    pts = [(x, 0.0) for x in COVER_X(xj, sg)]
    a, b = sorted((sg*(COV_IN - 1), sg*(COV_OUT + 1)))
    c = c.cut(holes_y(pts, 2.4, a, b))
    # Zugang zu den Verbindungsschrauben der Kopfhaelften (rechts)
    if sg > 0:
        c = c.cut(holes_y([(xj - 30.0, 0.0), (xj + XA - SERVO_SHAFT_OFF - SERVO_X/2 - 4.9, 0.0)], 7.0, a, b))
    return c

def ellbogen_welle(xj):
    return cyl_y(xj, 0, SHAFT_D/2, -SHAFT_E/2, SHAFT_E/2).val()

def ellbogen_lager(sg, xj):
    a, b = sorted((sg*(W_OUT - BEARING[2]), sg*W_OUT))
    return cyl_y(xj, 0, BEARING[1]/2, a, b).cut(cyl_y(xj, 0, BEARING[0]/2, a - 1, b + 1)).val()

# ---------------- Unterarm hinten (zwei Haelften), Koordinaten mittig: Y_L2 = Y_L1 - YOFF
XC0, XC1 = 85.4, 92.0                       # Quersteg
R4_BOT = 109.0                              # Gehaeuseunterseite R4 (Stecker zeigen zum Ellbogen)
_d4 = R4_BOT + 15.8
X4_TOP = SERVO_CASE_TOP + _d4               # 141.8
X4_HORN = HORN_FACE + _d4                   # 143.5
X4_PLATE = X4_TOP + 4.0                     # 145.8
BRG = (30.0, 42.0, 7.0)                     # Duennringlager 6806-2RS (DIN 625-1)
BRG_SEAT = 42.10                            # Testdruck 16.12.: 42,20 passt, sitzt aber etwas locker -> 0,10 kleiner
BRG_X0 = 172.0
HOUSING_END = BRG_X0 + BRG[2] + 3.0         # 182
WALL_Y = SERVO_Y/2 + 0.3                    # 12.7
HZ0, HZ1 = -13.7, 39.5                      # Gehaeuse unten/oben (Servo Z -10.2 .. 35.2)
CHEEK_R = 24.0
CB_Z = (-9.5, 11.0)
CHEEK_TOP = 41.0
YL = lambda y: y - YOFF
CY_L = (-CHEEK_OUT, -CHEEK_IN)
CY_R = (CHEEK_IN, CHEEK_OUT)

def r4_trsf():
    """Servo-x -> -Z, Servo-y -> +Y, Servo-z -> +X."""
    return trsf([(0, 0, 1, _d4), (0, 1, 0, 0), (-1, 0, 0, SERVO_SHAFT_OFF)])

def _housing(y0, y1):
    h = box(XC1 - 0.5, X4_PLATE, y0, y1, HZ0, HZ1)
    inner = box(XC1 - 1, X4_TOP, -WALL_Y, WALL_Y, HZ0 + 3.5, HZ1 - 4.0)
    h = h.cut(inner)
    tube = cq.Workplane("YZ").workplane(offset=X4_PLATE).circle(25).extrude(HOUSING_END - X4_PLATE)
    tube = tube.intersect(box(X4_PLATE - 1, HOUSING_END + 1, y0, y1, -30, 30))
    h = h.union(tube)
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_PLATE - 0.1).circle(18).extrude(BRG_X0 - X4_PLATE + 0.1))
    h = h.cut(cq.Workplane("YZ").workplane(offset=BRG_X0).circle(BRG_SEAT/2).extrude(BRG[2]))
    h = h.cut(cq.Workplane("YZ").workplane(offset=BRG_X0 + BRG[2] - 0.1).circle(37/2).extrude(5))
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_TOP - 1).circle(HORN_D/2 + 1.25).extrude(10))
    mp = [(ys, SERVO_SHAFT_OFF - xs) for xs, ys in SERVO_MOUNT]
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_TOP - 1).pushPoints(mp).circle(M2_CLEAR/2).extrude(10))
    h = h.cut(cq.Workplane("YZ").workplane(offset=X4_PLATE - M2_HEAD_CB).pushPoints(mp).circle(M2_HEAD_D/2).extrude(5))
    h = h.cut(box(XC1 + 2, R4_BOT - 3, -30, 30, 0, 28))                 # Kabelfenster
    return h

JOINT_CB = [(XC0 + 3.3, 6.5), (XC0 + 3.3, -5.0)]       # Quersteg (X, Z); V3.7b: mittig im Steg CB_Z, 1,25 mm ueber/unter den Koepfen
JOINT_TUBE = [(160.0, 21.5), (160.0, -21.5)]           # durch die Rohrwand
COVER_SCREWS = [(88.7, 30.0, "wange"), (128.0, 12.0, "wand"), (168.0, 0.0, "wand")]

def _wange(y0, y1):
    return cheek_xz(CHEEK_R, XC1, CB_Z[0], CHEEK_TOP, y0, y1)

def _wange_scheibe(sg):
    """Wange mit angeformter GT2-Scheibe 60 Z (Riemenebene wie Servoscheibe) und Nabe am Innenring 608."""
    from gt2 import gt2_teeth
    od = pd(Z_E_BIG) - 0.508; fl = od + 3.0
    def cy(r, y0, y1): a, b = sorted((sg*y0, sg*y1)); return cyl_y(0, 0, r, a, b)
    n = cy(5.6, W_OUT + 0.05, SC_Y0)                                  # Anlage nur am Innenring
    n = n.union(cy(fl/2, SC_Y0, SC_Y0 + FLANGE_T))
    t = gt2_teeth(Z_E_BIG, TEETH_W + 0.2).val()
    tr = gp_Trsf(); y0 = SC_Y0 + FLANGE_T - 0.1 if sg > 0 else -(SC_Y0 + FLANGE_T - 0.1)
    tr.SetValues(1, 0, 0, 0, 0, 0, sg, y0, 0, -sg, 0, 0)
    n = n.union(cq.Workplane("XY").add(t.moved(cq.Location(tr))))
    n = n.union(cy(fl/2, SC_Y1 - FLANGE_T, SC_Y1))
    n = n.union(cy(fl/2 - 1.5, SC_Y1, CHEEK_IN + 0.5))                  # Steg zur Wange
    n = n.union(cy(CHEEK_R, CHEEK_IN, CHEEK_OUT))
    n = n.cut(cy(SHAFT_HOLE/2, W_OUT - 1, SHAFT_E/2))                   # Sackloch fuer die Welle, V3.7: Schiebesitz nach Stufentest
    a, b = sorted((sg*(SC_Y0 + FLANGE_T), sg*(CHEEK_IN - 0.5)))
    n = n.cut(cq.Workplane("XZ").workplane(offset=-a).polarArray(11.5, 0, 360, 6).circle(4.2).extrude(-(b - a)))   # Erleichterung
    return n

def unterarm_links():
    g = _wange_scheibe(-1)
    g = g.union(_wange(*CY_L))
    g = g.union(box(XC0, XC1, CY_L[0], 0, *CB_Z))
    g = g.union(_housing(-WALL_Y - 4.0, 0))
    # V3.6: M3x45 mit Kopf in der Wange (Senkung 3,4 tief). Vorher M3x20 mit Senkung bis Y -14: Die Senkung Ø6,5 hoehlte
    # den nur 6,6 mm breiten Quersteg fast ganz aus (Restwand 0,05 mm seitlich, 0,25 mm unten).
    g = g.cut(holes_y(JOINT_CB, M3_CLEAR, -60, 0.1)).cut(holes_y(JOINT_CB, M3_HEAD_D, -60, CY_L[0] + M3_HEAD_CB))
    g = g.cut(holes_y(JOINT_TUBE, M3_CLEAR, -30, 0.1)).cut(holes_y(JOINT_TUBE, M3_HEAD_D, -30, -9.7))   # M3x16
    a, b = sorted((-1*(W_OUT - 1), -1*(SHAFT_E/2 + 0.2))); g = g.cut(cyl_y(0, 0, SHAFT_HOLE/2, a, b))   # V3.9: Sackloch auch durch die Wange (war 1,9 mm zu flach fuer die 80er Welle)
    return g

def unterarm_rechts():
    g = _wange_scheibe(1)
    g = g.union(_wange(*CY_R))
    g = g.union(box(XC0, XC1, 0, CY_R[1], *CB_Z))
    g = g.union(_housing(0, WALL_Y + 4.0))
    g = g.cut(holes_y(JOINT_CB + JOINT_TUBE, INSERT_HOLE, -0.1, INSERT_DEPTH))
    g = g.cut(holes_y(JOINT_CB + JOINT_TUBE, 3.2, -0.1, INSERT_DEPTH + 3))
    a, b = sorted((1*(W_OUT - 1), 1*(SHAFT_E/2 + 0.2))); g = g.cut(cyl_y(0, 0, SHAFT_HOLE/2, a, b))   # V3.9: Sackloch auch durch die Wange (war 1,9 mm zu flach fuer die 80er Welle)
    return g

# Unterarmhaube (zwei Halbschalen, je 3x ST2,2 ISO 7049)
UA_SECS = [(83.4, 0, 16.0, 90.4, 62.0, 6.0), (92.0, 0, 14.7, 90.4, 64.6, 6.0),   # V3.7b: breiter, 4 mm hoeher, Ecke R6 - die Wangen (bis Z 41, Y 43,1) lagen in der Haubenwand
           (120.0, 0, 13.0, 58.0, 60.0, 12.0),
           (150.0, 0, 7.0, 58.0, 70.0, 16.0), (182.0, 0, 0.0, 58.0, 58.0, 29.0)]
UA_T = 1.6

def unterarm_haube(seite):
    o = loft(UA_SECS)
    i = loft([(UA_SECS[0][0] + UA_T,) + inset([UA_SECS[0]], UA_T)[0][1:]] + inset(UA_SECS[1:-1], UA_T) +
             [(UA_SECS[-1][0] + 0.5,) + inset([UA_SECS[-1]], UA_T)[0][1:]])
    FASE = [(78, -8.5), (95, -12.5), (99.5, -12.5), (99.5, -24), (78, -24)]   # V3.7b: Ende senkrecht statt schraeg (vorher Federkante)
    fase = cq.Workplane("XZ").polyline(FASE).close().extrude(60, both=True)
    fase_i = cq.Workplane("XZ").polyline(FASE).close().offset2D(UA_T).extrude(60, both=True)
    h = o.cut(i).cut(fase_i)                     # V3.7b: Fase um UA_T groesser geschnitten, die 0,4-mm-Haut unten vorne entfaellt
    h = h.cut(cq.Workplane("YZ").workplane(offset=UA_SECS[0][0] - 1).center(0, 16).rect(30, 14).extrude(4))   # Kabel
    for x, z, kind in COVER_SCREWS:
        if kind == "wand":
            b = holes_y([(x, z)], 6.0, WALL_Y + 4.0 - 0.01, 40).intersect(o)
            h = h.union(b).union(b.mirror("XZ"))
        h = h.cut(holes_y([(x, z)], 2.4, -60, 60))                        # Durchgang ST2,2
    h = h.cut(cq.Workplane("XZ").center(HAUBE_EXIT[0], HAUBE_EXIT[1]).circle(HAUBE_EXIT[2]/2).extrude(-60))   # V3.5: Kabelaustritt rechts
    # V3.5: Fase unten vorne, Freigang zum Ellbogenkopf bei voller Faltung (d1 greifen, Basis 12 mm hoeher)
    h = h.cut(fase)
    for cy in (CY_L, CY_R):   # V3.7b: Schlitze in der hinteren Stirnwand, durch die die Wangen laufen (vorher ueberlappten sie die Stirnwand)
        h = h.cut(box(UA_SECS[0][0] - 1, UA_SECS[0][0] + UA_T + 0.1, cy[0] - 0.3, cy[1] + 0.3, CB_Z[0] - 0.3, CHEEK_TOP + 0.3))
    # V3.9: Stirnwand auch zwischen den Wangen offen, sonst greift sie hinter die Wange und die Haube geht nicht seitlich drauf
    h = h.cut(box(UA_SECS[0][0] - 1, UA_SECS[0][0] + UA_T + 0.1, CY_L[0] - 0.3, CY_R[1] + 0.3, CB_Z[0] - 0.3, CHEEK_TOP + 0.3))
    h = h.intersect(box(70, 200, -60, 0, -60, 60) if seite < 0 else box(70, 200, 0, 60, -60, 60))
    return h

HAUBE_EXIT = (158.0, 16.0, 9.0)             # X, Z, Durchmesser (rechte Haubenhaelfte)
UAV_WIN = (198.0, 223.0, 9.0)               # Fenster fuer Wandler und Verteiler: X0, X1, halbe Hoehe (Z)

# ---------------- Unterarm vorne (dreht mit R4), Nickservo P (STS3032)
P_X = L2                                    # Nickachse
P_Y0 = 14.0                                 # V3.8: Servo-Unterseite bei Y (Horn zeigt nach -Y); Servo 5,5 laenger -> je 2,75 nach aussen
P_HORN_Y = P_Y0 - S.HORN_TOP                # -19,0
P_EAR_Y = P_Y0 - S.EAR_Z0                   # -7,0 (Auflage der Laschen)
PIN_WALL = (P_Y0 + 0.3, P_Y0 + 7.3)         # V3.8: 14,3 .. 21,3, Wand fuer den eingepressten Stift 8x16

def p_trsf():
    """STS3032: x -> +X (Welle bei P_X), y -> +Z, z -> -Y."""
    return trsf([(1, 0, 0, P_X - S.SHAFT_X), (0, 0, -1, P_Y0), (0, 1, 0, 0)])

COLLAR_X = (BRG_X0 + BRG[2] + 0.1, HOUSING_END + 0.8)      # Bund vor dem Lager
STUB_X1, STUB_SX = 195.0, 189.0

def drehzapfen():
    """V3.9 T3-3a: von vorne durch das eingebaute 6806 auf das Horn gesteckt, 4x M3x6 gerade von vorne erreichbar.
    Vorher sass hinter dem Lager ein Bund D 33 (Lager nicht montierbar), und der Traeger verdeckte drei Hornschrauben."""
    x1 = X4_PLATE + GAP_ROT; xk = x1 + (BRG[0] - 0.4 - 19.5)/2; wp = lambda x: cq.Workplane("YZ").workplane(offset=x)
    v = wp(X4_HORN).circle(19.5/2).extrude(x1 - X4_HORN + 0.01)
    v = v.union(wp(x1).circle(19.5/2).workplane(offset=xk - x1).circle(BRG[0]/2 - 0.2).loft())
    v = v.union(wp(xk).circle(BRG[0]/2 - 0.2).extrude(BRG_X0 - 0.5 - xk)).union(wp(BRG_X0 - 0.5).circle(BRG[0]/2).extrude(STUB_X1 - BRG_X0 + 0.5))
    v = v.union(wp(COLLAR_X[0]).circle(33/2).extrude(COLLAR_X[1] - COLLAR_X[0])).faces(">X").edges("%CIRCLE").chamfer(0.6)
    hp = [(p[1], p[0]) for p in [(z, y) for y, z in horn_pts()]]
    v = v.cut(wp(X4_HORN - 0.1).pushPoints(hp).circle(3.2/2).extrude(100)).cut(wp(X4_HORN + 3.4).pushPoints(hp).circle(M3_HEAD_D/2).extrude(100))
    v = v.cut(wp(X4_HORN - 0.1).circle(3.4).extrude(HORN_SCREW_HEAD[1] + 0.5))
    for a in (0, 90, 180, 270):
        v = v.cut(cq.Workplane("XY").workplane(offset=BRG[0]/2 - INSERT_DEPTH).center(STUB_SX, 0).circle(INSERT_HOLE/2).extrude(10).rotate((0, 0, 0), (1, 0, 0), a))
    return v

def unterarm_vorne():
    # V3.9: vorderes Teil, sitzt als Huelse auf dem Drehzapfen (4x M3x8 ISO 7380 radial)
    x0b = COLLAR_X[1] + 0.1
    beam = cq.Workplane("YZ").placeSketch(section(x0b, 0, 0, 38, 38, 19), section(P_X - 22, 0, 0, 28, 28, 14)).loft()
    beam = beam.cut(cq.Workplane("YZ").placeSketch(section(x0b + 3, 0, 0, 32, 32, 16), section(P_X - 25, 0, 0, 22, 22, 11)).loft())
    huelse = cq.Workplane("YZ").workplane(offset=x0b).circle(19.0).extrude(STUB_X1 + 1.5 - x0b).faces(">X").edges().chamfer(1.0)
    v = beam.union(huelse).cut(cq.Workplane("YZ").workplane(offset=x0b - 1).circle(BRG[0]/2 + 0.12).extrude(STUB_X1 + 3 - x0b))
    for a in (0, 90, 180, 270):
        v = v.cut(cq.Workplane("XY").workplane(offset=10).center(STUB_SX, 0).circle(M3_CLEAR/2).extrude(20).rotate((0, 0, 0), (1, 0, 0), a))
    # Nickservo-Aufnahme
    bx0, bx1 = P_X - 22, P_X + 10.5
    plate = box(bx0, bx1, P_EAR_Y, P_EAR_Y + 3, -9, 9)                      # V3.6: Z +-9 (vorher +-7: 0,75-mm-Stege neben dem Servo)
    cut_x0 = P_X - S.SHAFT_X - S.BODY_L/2 - 0.2
    plate = plate.cut(box(cut_x0, cut_x0 + S.BODY_L + 0.4, P_EAR_Y - 1, P_EAR_Y + 4, -S.BODY_W/2 - 0.2, S.BODY_W/2 + 0.2))
    ears = [(P_X - S.SHAFT_X + hx, hy) for hx, hy in S.EAR_HOLES]          # V3.8b: 4 Laschenloecher
    plate = plate.cut(holes_y(ears, 1.8, P_EAR_Y - 1, P_EAR_Y + 4))          # Vorbohrung Blechschraube ST2,2
    rails = box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], S.BODY_W/2 + 0.5, S.BODY_W/2 + 3.5)
    rails = rails.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], -S.BODY_W/2 - 3.5, -S.BODY_W/2 - 0.5))
    wall = box(P_X - 12, P_X + 6, PIN_WALL[0], PIN_WALL[1], -9, 9)
    wall = wall.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[1], -9, 9).cut(box(bx0 - 1, P_X + 1, P_EAR_Y - 1, PIN_WALL[0] + 0.01, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3)))
    wall = wall.cut(holes_y([(P_X, 0)], PIN_HOLE, PIN_WALL[0] - 1, PIN_WALL[1] + 1))   # Stift 8x16 (Wellenrest) eingepresst, V3.7: Presssitz nach Stufentest
    v = v.union(plate).union(rails).union(wall)
    # Fase oben am Traegerende: Freigang fuer den Handkoerper beim Nicken > 95 Grad (waagrechtes Greifen nah am Roboter)
    FA, FB = (P_X - 44, 12.0), (P_X - 21, 3.8)                               # V3.8: Fase tiefer (vorher 6,6): Greifer 11 mm laenger -> Nicken bis 108 Grad
    fase = (cq.Workplane("XZ").polyline([FA, FB, (P_X - 21, 30), (P_X - 44, 30)]).close()
            .extrude(30, both=True))
    v = v.cut(fase)
    # V3.6: 2,2-mm-Deckel unter der Fase (vorher streifte die Fase den Hohlraum, Haut 0,2 mm)
    dl = math.hypot(FB[0] - FA[0], FB[1] - FA[1]); n = ((FB[1] - FA[1])/dl, -(FB[0] - FA[0])/dl)
    band = (cq.Workplane("XZ").polyline([FA, FB, (FB[0] + 2.2*n[0], FB[1] + 2.2*n[1]),
                                         (FA[0] + 2.2*n[0], FA[1] + 2.2*n[1])]).close().extrude(30, both=True))
    outer = cq.Workplane("YZ").placeSketch(section(x0b, 0, 0, 38, 38, 19), section(P_X - 22, 0, 0, 28, 28, 14)).loft()
    v = v.union(band.intersect(outer))
    # V3.8: Schraege an der hinteren Oberkante von Fuehrungsleisten/Wand (Quersteg der Hand streifte bei 108 Grad Nicken)
    v = v.cut(cq.Workplane("XZ").polyline([(P_X - 22.5, 6.8), (P_X - 15.5, 10.5), (P_X - 22.5, 10.5)]).close().extrude(30, both=True))
    v = v.cut(box(P_X - S.SHAFT_X - S.BODY_L/2 - 0.3, P_X - S.SHAFT_X + S.BODY_L/2 + 0.3, P_HORN_Y - 1, P_Y0 + 0.3, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3))
    # V3.5: Fenster auf der +Y-Seite fuer Spannungswandler und Verteiler (liegen innen im Rohr)
    v = v.cut(box(UAV_WIN[0], UAV_WIN[1], 4.0, 30.0, -UAV_WIN[2], UAV_WIN[2]).edges("|Y").fillet(3.0))
    # V3.8b: Servokabel Nicken kommt vorne (Wellenseite) heraus -> Kanal an der -Z-Seite neben dem Servo zurueck ins Rohr
    cy = P_Y0 - sum(S.CABLE_Z)/2
    v = v.cut(box(P_X - 23.0, P_X - S.SHAFT_X + S.BODY_L/2 + 1.5, cy - 3.0, cy + 3.0, -S.BODY_W/2 - 5.0, -S.BODY_W/2 - 0.2))
    v = v.cut(cq.Workplane("YZ").workplane(offset=P_X - 28.0).center(4.5, -6.0).circle(2.8).extrude(8.0))   # durch die Stirnwand ins Rohr (r < 10,3)
    return v

def rohr_lager():
    """Referenzkoerper Lager 6806."""
    return (cq.Workplane("YZ").workplane(offset=BRG_X0).circle(BRG[1]/2).circle(BRG[0]/2).extrude(BRG[2])).val()

def _hull2_y(x1, r1, x2, r2, y0, y1):
    """Konvexe Huelle zweier Kreise (Mittelpunkte auf Z = 0) in der XZ-Ebene, Dicke y0..y1."""
    d = abs(x1 - x2); s = (r1 - r2)/d; c = math.sqrt(1 - s*s)
    sgn = 1 if x1 > x2 else -1
    nx = -s*sgn
    pts = [(x1 + r1*nx, r1*c), (x2 + r2*nx, r2*c), (x2 + r2*nx, -r2*c), (x1 + r1*nx, -r1*c)]
    poly = cq.Workplane("XZ").workplane(offset=-y0).polyline(pts).close().extrude(-(y1 - y0))
    return poly.union(cyl_y(x1, 0, r1, y0, y1)).union(cyl_y(x2, 0, r2, y0, y1))

def riemen(xj, sg):
    """Riemen GT2 9 mm als Referenzkoerper (Teilkreis -0,75 / +0,63)."""
    rb, rs = pd(Z_E_BIG)/2, pd(Z_E_SMALL)/2
    xs = xj + (XA if sg < 0 else XB)
    y0 = SC_Y0 + FLANGE_T + 0.5; a, b = sorted((sg*y0, sg*(y0 + BELT_W)))
    return _hull2_y(xj, rb + 0.63, xs, rs + 0.63, a, b).cut(_hull2_y(xj, rb - 0.75, xs, rs - 0.75, a - 1, b + 1)).val()
