"""Version 3: Doppelter Ellbogen (2x STS3215 koaxial), Unterarm mit Drehachse (STS3215 + Lager 6806),
Unterarm-Vorderteil mit Aufnahme fuer den Nickservo (STS3032).
Glied 2 (Unterarm hinten): Ursprung Ellbogenachse, X entlang Unterarm.
Glied 2b (Unterarm vorne): dreht um die X-Achse von Glied 2."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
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

# ---------------- Ellbogen: zwei STS3215, beide Gehaeuse zum Oberarm hin (E2 um X gedreht)
E2_BOT = 24.2                               # Gehaeuseunterseite E2 bei Y (Gegenlager-Hoerner 0,5 mm Luft)
_c2 = E2_BOT + 15.8                         # Y = z_s + _c2 = 40
Y2_CASETOP = SERVO_CASE_TOP + _c2           # 57.0
Y2_HORNFACE = HORN_FACE + _c2               # 58.7
Y2_PLATE_OUT = Y2_CASETOP + 4.0             # 61.0
# Ellbogenlager: je ein Duennringlager 6805-2RS (25x37x7, DIN 625-1) aussen auf der Seitenwand
EBRG = (25.0, 37.0, 7.0)
EBRG_SEAT = 37.15                           # Presssitz, wie 608 (nach Testdruck anpassen)
EBOSS_R = 21.6
def _elbow_y(s):
    """s = -1 (E1, links) / +1 (E2, rechts): Plattenaussenseite, Lager innen/aussen, Wange innen/aussen."""
    yo = Y_PLATE_OUT if s < 0 else Y2_PLATE_OUT
    b_in = yo + s*0.6; b_out = b_in + s*EBRG[2]
    c_in = b_out + s*GAP_ROT; c_out = c_in + s*PRONG_T
    return yo, b_in, b_out, c_in, c_out
_L, _R = _elbow_y(-1), _elbow_y(1)
Y_PRONG_IN_H, Y_PRONG_OUT_H = _L[3], _L[4]          # -28.8 / -33.8
Y2_PRONG_IN, Y2_PRONG_OUT = _R[3], _R[4]            #  69.4 /  74.4
YOFF = (Y_PRONG_IN_H + Y2_PRONG_IN)/2       # 20.3: Unterarm mittig zwischen den Gabelwangen
Y_SPLIT = YOFF                              # Trennebene Ellbogenkopf
assert abs(YOFF - ARM_YOFF) < 1e-6

def e2_trsf(xj):
    return trsf([(1, 0, 0, xj - SERVO_SHAFT_OFF), (0, 0, 1, _c2), (0, -1, 0, 0)])

# Ellbogenkopf (Glied 1): traegt beide Servos und ist zugleich die Verkleidung
HEAD_Z = 22.0                               # halbe Hoehe = Radius vorne
HEAD_BACK = 80.0                            # gerader Teil bis xj - 80
NECK = 100.0                                # Uebergang zur Oberarmschale ab xj - 100
SHELL_SEC = (-21.0, 14.8, 18.8, 8.0)        # Oberarmschale: Y0, Y1, halbe Hoehe, Radius
TOP_T, SIDE_T = 2.0, 4.0
HEAD_SCREWS = [(15.5, 0.0), (-20.0, 16.0), (-20.0, -16.0), (-62.0, 14.5), (-62.0, -14.5)]   # relativ zu xj

def _head_outer(xj, grow=0.0):
    y0, y1 = Y_PLATE_OUT - grow, Y2_PLATE_OUT + grow
    hz = HEAD_Z + grow
    sy0, sy1, sh, sr = SHELL_SEC
    l = loft([(xj - NECK, (sy0 + sy1)/2, 0, sy1 - sy0, 2*sh, sr), (xj - HEAD_BACK, (y0 + y1)/2, 0, y1 - y0, 2*hz, 8.0)])
    body = box(xj - HEAD_BACK - 0.01, xj, y0, y1, -hz, hz)
    body = body.edges("|X").fillet(8.0)
    nose = cyl_y(xj, 0, hz, y0, y1)
    return l.union(body).union(nose)

def _head_inner(xj):
    y0, y1 = Y_CASETOP, Y2_CASETOP
    hz = HEAD_Z - TOP_T
    sy0, sy1, sh, sr = SHELL_SEC
    t = 1.6
    l = loft([(xj - NECK - 0.5, (sy0 + sy1)/2, 0, sy1 - sy0 - 2*t, 2*(sh - t), sr - t),
              (xj - HEAD_BACK, (y0 + y1)/2, 0, y1 - y0, 2*hz, 6.0)])
    body = box(xj - HEAD_BACK - 0.01, xj, y0, y1, -hz, hz).edges("|X").fillet(6.0)
    nose = cyl_y(xj, 0, hz, y0, y1)
    return l.union(body).union(nose)

def ellbogenkopf(xj, half=None):
    """half: None (ganz), 'l' (Y < Y_SPLIT, mit Rohraufnahme, E1) oder 'r' (E2)."""
    h = _head_outer(xj).cut(_head_inner(xj))
    zr = SERVO_Y/2 + 0.3
    # Servoauflage-Rippen (Gehaeuse liegt zwischen Z +-12,7)
    for s in (1, -1):
        h = h.union(box(xj - 37, xj + 11, Y_CASETOP, Y2_CASETOP, min(s*zr, s*(HEAD_Z - 1)), max(s*zr, s*(HEAD_Z - 1))))
    # Rohraufnahme mit Stegen zu den Waenden
    xs0, xs1 = xj - 82, xj - 36
    sock = box(xs0, xs1, -12.5, 12.5, -12.5, 12.5)
    sock = sock.union(box(xs0, xs1, -2.5, 2.5, 12, HEAD_Z - 1)).union(box(xs0, xs1, -2.5, 2.5, -HEAD_Z + 1, -12))
    sock = sock.union(box(xs0, xs1, Y_CASETOP - 1, -12, -2.5, 2.5))
    sock = sock.intersect(_head_outer(xj))
    h = h.union(sock)
    h = h.cut(box(xj - 83 - 30, xj - 82 + SOCKET_DEPTH, -TUBE_FIT/2, TUBE_FIT/2, -TUBE_FIT/2, TUBE_FIT/2))
    xp = xj - 82 + SOCKET_DEPTH/2
    h = h.cut(holes_y([(xp, 0)], M3_CLEAR, Y_PLATE_OUT - 1, 13))
    h = h.cut(cyl_y(xp, 0, M3_HEAD_D/2, Y_PLATE_OUT - 1, Y_PLATE_OUT + M3_HEAD_CB))
    h = h.cut(hex_pocket_y(xp, 0, 12.5 - M3_NUT_H - 0.2, M3_NUT_H + 1))
    # Hornoeffnungen und M2-Befestigung beider Servos (Senkungen aussen)
    mp = [(xs - SERVO_SHAFT_OFF + xj, ys) for xs, ys in SERVO_MOUNT]
    for sgn in (-1, 1):
        yo, b_in, b_out, _, _ = _elbow_y(sgn)
        a, b = sorted((yo - sgn*1.0, b_out))
        h = h.union(cyl_y(xj, 0, EBOSS_R, a, b))                                     # Lagerbuchse
        a, b = sorted((b_in, b_out + sgn*0.1)); h = h.cut(cyl_y(xj, 0, EBRG_SEAT/2, a, b))   # Lagersitz
        a, b = sorted((yo - sgn*0.01, b_in + sgn*0.01)); h = h.cut(cyl_y(xj, 0, 16.5, a, b))  # Bord fuer Aussenring
    for yc, yo, sgn in ((Y_CASETOP, Y_PLATE_OUT, -1), (Y2_CASETOP, Y2_PLATE_OUT, 1)):
        a, b = sorted((yc - sgn, yo + sgn))
        h = h.cut(cyl_y(xj, 0, HORN_D/2 + 1.25, a, b))
        h = h.cut(holes_y(mp, M2_CLEAR, a, b))
        ca, cb = sorted((yo - sgn*M2_HEAD_CB, yo + sgn))
        h = h.cut(holes_y(mp, M2_HEAD_D, ca, cb))
    # Verbindung der Haelften: Bosse, M3x20 von rechts (tiefe Senkung) in Einsaetze links
    pts = [(xj + dx, z) for dx, z in HEAD_SCREWS]
    boss = holes_y(pts, 7.5, Y_SPLIT - 7, Y_SPLIT + 13.5)
    for x, z in pts:                                       # Stege zur naechsten Wand
        if abs(z) > 1: boss = boss.union(box(x - 3.75, x + 3.75, Y_SPLIT - 7, Y_SPLIT + 13.5, *sorted((z, (HEAD_Z + 1)*(1 if z > 0 else -1)))))
        else: boss = boss.union(box(x, xj + HEAD_Z + 1, Y_SPLIT - 7, Y_SPLIT + 13.5, -3.75, 3.75))
    boss = boss.intersect(_head_outer(xj))
    h = h.union(boss)
    h = h.cut(holes_y(pts, INSERT_HOLE, Y_SPLIT - INSERT_DEPTH, Y_SPLIT + 0.01))
    h = h.cut(holes_y(pts, M3_CLEAR, Y_SPLIT - 0.01, Y2_PLATE_OUT + 1))
    h = h.cut(holes_y(pts, M3_HEAD_D, Y_SPLIT + 13.5, Y2_PLATE_OUT + 1))          # Kopf 14 mm vor dem Einsatz -> M3x20
    # Platz fuer die Servokoerper selbst (Bosse duerfen nicht hineinragen)
    if half == "l": h = h.intersect(box(xj - 200, xj + 50, -60, Y_SPLIT, -60, 60))
    if half == "r": h = h.intersect(box(xj - 200, xj + 50, Y_SPLIT, 90, -60, 60))
    return h

# ---------------- Unterarm hinten (zwei Haelften), Koordinaten mittig: Y_L2 = Y_L1 - YOFF
XC0, XC1 = 85.4, 92.0                       # Quersteg
R4_BOT = 109.0                              # Gehaeuseunterseite R4 (Stecker zeigen zum Ellbogen)
_d4 = R4_BOT + 15.8
X4_TOP = SERVO_CASE_TOP + _d4               # 141.8
X4_HORN = HORN_FACE + _d4                   # 143.5
X4_PLATE = X4_TOP + 4.0                     # 145.8
BRG = (30.0, 42.0, 7.0)                     # Duennringlager 6806-2RS (DIN 625-1)
BRG_SEAT = 42.15
BRG_X0 = 172.0
HOUSING_END = BRG_X0 + BRG[2] + 3.0         # 182
WALL_Y = SERVO_Y/2 + 0.3                    # 12.7
HZ0, HZ1 = -13.7, 39.5                      # Gehaeuse unten/oben (Servo Z -10.2 .. 35.2)
CHEEK_R = 24.0
CB_Z = (-9.5, 11.0)
CHEEK_TOP = 41.0
YL = lambda y: y - YOFF
CY_L = (YL(Y_PRONG_OUT_H), YL(Y_PRONG_IN_H))       # -46.5 .. -41.5
CY_R = (YL(Y2_PRONG_IN), YL(Y2_PRONG_OUT))         #  41.5 ..  46.5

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

JOINT_CB = [(XC0 + 3.3, 6.0), (XC0 + 3.3, -6.0)]       # Quersteg (X, Z)
JOINT_TUBE = [(160.0, 21.5), (160.0, -21.5)]           # durch die Rohrwand
COVER_SCREWS = [(88.7, 30.0, "wange"), (128.0, 12.0, "wand"), (168.0, 0.0, "wand")]

def _wange(y0, y1):
    return cheek_xz(CHEEK_R, XC1, CB_Z[0], CHEEK_TOP, y0, y1)

def _nabe(sgn):
    """Nabe der Gabelwange: Schulter am Innenring, Sitz im Innenring (25), Zapfen durch die Platte bis zum Horn."""
    yo, b_in, b_out, c_in, c_out = _elbow_y(sgn)
    yh = Y_HORNFACE if sgn < 0 else Y2_HORNFACE
    a, b = sorted((YL(c_in), YL(b_out - sgn*0.05))); n = cyl_y(0, 0, 14.0, a, b)
    a, b = sorted((YL(c_in), YL(b_in))); n = n.union(cyl_y(0, 0, EBRG[0]/2, a, b))
    a, b = sorted((YL(b_in), YL(yh))); n = n.union(cyl_y(0, 0, 21.5/2, a, b))
    return n

def unterarm_links():
    g = _nabe(-1)
    g = g.union(_wange(*CY_L))
    g = g.union(box(XC0, XC1, CY_L[0], 0, *CB_Z))
    g = g.union(_housing(-WALL_Y - 4.0, 0))
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, CY_L[0] - 1, YL(Y_HORNFACE) + 0.1))
    g = g.cut(holes_y(hp, M3_HEAD_D, CY_L[0] - 1, YL(Y_HORNFACE) - 3.4))
    g = g.cut(cyl_y(0, 0, 3.4, YL(Y_HORNFACE) - HORN_SCREW_HEAD[1] - 0.5, YL(Y_HORNFACE) + 0.1))
    g = g.cut(holes_y(JOINT_CB, M3_CLEAR, -60, 0.1)).cut(holes_y(JOINT_CB, M3_HEAD_D, -60, -14.0))      # M3x20
    g = g.cut(holes_y(JOINT_TUBE, M3_CLEAR, -30, 0.1)).cut(holes_y(JOINT_TUBE, M3_HEAD_D, -30, -9.7))   # M3x16
    return g

def unterarm_rechts():
    g = _nabe(1)
    g = g.union(_wange(*CY_R))
    g = g.union(box(XC0, XC1, 0, CY_R[1], *CB_Z))
    g = g.union(_housing(0, WALL_Y + 4.0))
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, YL(Y2_HORNFACE) - 0.1, CY_R[1] + 1))
    g = g.cut(holes_y(hp, M3_HEAD_D, YL(Y2_HORNFACE) + 3.4, CY_R[1] + 1))
    g = g.cut(cyl_y(0, 0, 3.4, YL(Y2_HORNFACE) - 0.1, YL(Y2_HORNFACE) + HORN_SCREW_HEAD[1] + 0.5))
    g = g.cut(holes_y(JOINT_CB + JOINT_TUBE, INSERT_HOLE, -0.1, INSERT_DEPTH))
    g = g.cut(holes_y(JOINT_CB + JOINT_TUBE, 3.2, -0.1, INSERT_DEPTH + 3))
    return g

# Unterarmhaube (zwei Halbschalen, je 3x ST2,2 ISO 7049)
UA_SECS = [(83.4, 0, 15.85, 112.2, 54.3, 10.0), (92.0, 0, 13.7, 112.2, 58.6, 10.0), (124.0, 0, 13.0, 58.0, 60.0, 12.0),
           (150.0, 0, 7.0, 58.0, 70.0, 16.0), (182.0, 0, 0.0, 58.0, 58.0, 29.0)]
UA_T = 1.6

def unterarm_haube(seite):
    o = loft(UA_SECS)
    i = loft([(UA_SECS[0][0] + UA_T,) + inset([UA_SECS[0]], UA_T)[0][1:]] + inset(UA_SECS[1:-1], UA_T) +
             [(UA_SECS[-1][0] + 0.5,) + inset([UA_SECS[-1]], UA_T)[0][1:]])
    h = o.cut(i)
    h = h.cut(cq.Workplane("YZ").workplane(offset=UA_SECS[0][0] - 1).center(0, 16).rect(30, 14).extrude(4))   # Kabel
    for x, z, kind in COVER_SCREWS:
        if kind == "wand":
            b = holes_y([(x, z)], 6.0, WALL_Y + 4.0 - 0.01, 40).intersect(o)
            h = h.union(b).union(b.mirror("XZ"))
        h = h.cut(holes_y([(x, z)], 2.4, -60, 60))                        # Durchgang ST2,2
    h = h.intersect(box(70, 200, -60, 0, -60, 60) if seite < 0 else box(70, 200, 0, 60, -60, 60))
    return h

# ---------------- Unterarm vorne (dreht mit R4), Nickservo P (STS3032)
P_X = L2                                    # Nickachse
P_Y0 = 11.25                                # Servo-Unterseite bei Y (Horn zeigt nach -Y)
P_HORN_Y = P_Y0 - S.HORN_TOP                # -16.25
P_EAR_Y = P_Y0 - S.EAR_Z0                   # -4.25 (Auflage der Laschen)
PIN_WALL = (12.0, 19.0)                     # Wand mit Einsatz fuer ISO 7379-4-M3-6 (Gewinde 7 mm)

def p_trsf():
    """STS3032: x -> +X (Welle bei P_X), y -> +Z, z -> -Y."""
    return trsf([(1, 0, 0, P_X - S.SHAFT_X), (0, 0, -1, P_Y0), (0, 1, 0, 0)])

def unterarm_vorne():
    v = cq.Workplane("YZ").workplane(offset=X4_HORN).circle(19.5/2).extrude(X4_PLATE + GAP_ROT - X4_HORN)
    v = v.union(cq.Workplane("YZ").workplane(offset=X4_PLATE + GAP_ROT).circle(BRG[0]/2).extrude(HOUSING_END + 1 - X4_PLATE - GAP_ROT))
    v = v.union(cq.Workplane("YZ").workplane(offset=165.0).circle(33/2).extrude(BRG_X0 - 165.0))
    x0b = HOUSING_END + 0.8
    beam = cq.Workplane("YZ").placeSketch(section(x0b, 0, 0, 38, 38, 19), section(P_X - 22, 0, 0, 28, 28, 14)).loft()
    beam = beam.cut(cq.Workplane("YZ").placeSketch(section(x0b + 3, 0, 0, 32, 32, 16), section(P_X - 25, 0, 0, 22, 22, 11)).loft())
    v = v.union(beam)
    # Nickservo-Aufnahme
    bx0, bx1 = P_X - 22, P_X + 10.5
    plate = box(bx0, bx1, P_EAR_Y, P_EAR_Y + 3, -7, 7)
    cut_x0 = P_X - S.SHAFT_X - S.BODY_L/2 - 0.2
    plate = plate.cut(box(cut_x0, cut_x0 + S.BODY_L + 0.4, P_EAR_Y - 1, P_EAR_Y + 4, -S.BODY_W/2 - 0.2, S.BODY_W/2 + 0.2))
    ears = [(P_X - S.SHAFT_X + s*S.EAR_HOLE_X, 0) for s in (1, -1)]
    plate = plate.cut(holes_y(ears, 1.8, P_EAR_Y - 1, P_EAR_Y + 4))          # M2 Blechschrauben (Annahme)
    rails = box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], S.BODY_W/2 + 0.5, S.BODY_W/2 + 3.5)
    rails = rails.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[0], -S.BODY_W/2 - 3.5, -S.BODY_W/2 - 0.5))
    wall = box(P_X - 12, P_X + 6, PIN_WALL[0], PIN_WALL[1], -9, 9)
    wall = wall.union(box(bx0, P_X - 6, P_EAR_Y, PIN_WALL[1], -9, 9).cut(box(bx0 - 1, P_X + 1, P_EAR_Y - 1, PIN_WALL[0] + 0.01, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3)))
    wall = wall.cut(holes_y([(P_X, 0)], INSERT_HOLE, PIN_WALL[0] - 1, PIN_WALL[1] + 1))   # Einsatz fuer Passschulterschraube
    v = v.union(plate).union(rails).union(wall)
    # Fase oben am Traegerende: Freigang fuer den Handkoerper beim Nicken > 95 Grad (waagrechtes Greifen nah am Roboter)
    fase = (cq.Workplane("XZ").polyline([(P_X - 44, 14.5), (P_X - 21, 6.6), (P_X - 21, 30), (P_X - 44, 30)]).close()
            .extrude(30, both=True))
    v = v.cut(fase)
    v = v.cut(box(P_X - S.SHAFT_X - S.BODY_L/2 - 0.3, P_X - S.SHAFT_X + S.BODY_L/2 + 0.3, P_HORN_Y - 1, P_Y0 + 0.3, -S.BODY_W/2 - 0.3, S.BODY_W/2 + 0.3))
    # Hornschrauben R4 von vorne (lange Senkungen)
    hp = [(z, y) for y, z in horn_pts()]
    hp = [(p[1], p[0]) for p in hp]
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN - 0.1).pushPoints(hp).circle(3.2/2).extrude(HOUSING_END + 10 - X4_HORN))
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN + 3.4).pushPoints(hp).circle(M3_HEAD_D/2).extrude(HOUSING_END + 10 - X4_HORN))
    v = v.cut(cq.Workplane("YZ").workplane(offset=X4_HORN - 0.1).circle(3.4).extrude(HORN_SCREW_HEAD[1] + 0.5))
    return v

def rohr_lager():
    """Referenzkoerper Lager 6806."""
    return (cq.Workplane("YZ").workplane(offset=BRG_X0).circle(BRG[1]/2).circle(BRG[0]/2).extrude(BRG[2])).val()

def ellbogen_lager(sgn, xj):
    """Referenzkoerper Lager 6805 (Glied 1)."""
    _, b_in, b_out, _, _ = _elbow_y(sgn)
    a, b = sorted((b_in, b_out))
    return cyl_y(xj, 0, EBRG[1]/2, a, b).cut(cyl_y(xj, 0, EBRG[0]/2, a - 1, b + 1)).val()
