"""Teil 1: Schulter. Grundplatte (ersetzt 1.Layerbasis), 2 Wangen mit 608-Lagern,
Servohalter mit Langloechern zum Riemenspannen, GT2-Scheibe 40 Zaehne fuer den Servo."""
import math, cadquery as cq
from OCP.gp import gp_Trsf, gp_Vec
from params import *
from gt2 import gt2_teeth, root_radius

XS, ZS = SHOULDER
Y_HORN = SERVO_FACE_Y - (HORN_FACE - SERVO_CASE_TOP)      # Hornflaeche in Welt-Y (-11.8)
Y0_SERVO = SERVO_FACE_Y + SERVO_CASE_TOP                  # Y = Y0 - z_servo

def servo_to_world(xp=None):
    """Servo-x -> -X, Servo-y -> -Z, Servo-z (Welle) -> -Y."""
    xp = SERVO_XP if xp is None else xp
    t = gp_Trsf()
    t.SetValues(-1, 0, 0, xp + SERVO_SHAFT_OFF,
                 0, 0, -1, Y0_SERVO,
                 0, -1, 0, SERVO_ZC)
    return cq.Location(t)

def s2w(xs, ys):
    return SERVO_XC - xs, SERVO_ZC - ys

# ---------------------------------------------------------------- Grundplatte
HUB_D = 30.0

def grundplatte():
    p = cq.Workplane("XY").rect(PLATE, PLATE).extrude(PLATE_T).edges("|Z").fillet(3)
    # V3.4: Nabe nach unten durch den Drehteller bis aufs Basis-Horn (Hornflaeche bei Z -9,2)
    import basis as B
    p = p.union(cq.Workplane("XY").workplane(offset=B.HORN_FACE_Z + 0.5).circle(HUB_D/2).extrude(-B.HORN_FACE_Z - 0.5 + 0.1)
                .faces("<Z").edges().chamfer(0.8))
    p = p.union(cq.Workplane("XY").workplane(offset=B.HORN_FACE_Z).circle(HORN_D/2 - 0.5).extrude(0.6))
    # Drehteller-Loecher (Tobias)
    h = TT_PITCH/2
    # V3.7c: Einsaetze von unten fuer die obere Drehtellerplatte (4x M3x6 ISO 7380 von unten)
    p = p.cut(cq.Workplane("XY").workplane(offset=-0.01).pushPoints([(h,h),(-h,h),(h,-h),(-h,-h)]).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))
    # Basis-Horn: 4x M3x16 von oben, Lochkreis 14, Kopf sitzt bei Z = Hornflaeche + 16 - 3,5
    r = HORN_PCD/2
    hp = [(r,0),(-r,0),(0,r),(0,-r)]
    z_head = B.HORN_FACE_Z + 16.0 - 3.5
    p = p.cut(cq.Workplane("XY").workplane(offset=B.HORN_FACE_Z - 0.1).pushPoints(hp).circle(M3_CLEAR/2).extrude(PLATE_T - B.HORN_FACE_Z + 0.2))
    # V3.7b: Kopfsenkungen und Mittelloch als eine Tasche (vorher blieben zwischen ihnen 0,25-mm-Stege stehen)
    p = p.cut(cq.Workplane("XY").workplane(offset=z_head).circle(HORN_PCD/2 + M3_HEAD_D/2 + 0.3).extrude(PLATE_T - z_head + 0.1))
    # mittige Bohrung: Zugang zur Hornschraube
    p = p.cut(cq.Workplane("XY").workplane(offset=B.HORN_FACE_Z - 0.1).circle(7/2).extrude(PLATE_T - B.HORN_FACE_Z + 0.2))
    # Kabelschlitz (Tobias)
    x0,x1,y0,y1 = CABLE_SLOT
    lx, ly = x1-x0, y1-y0
    p = p.cut(cq.Workplane("XY").center((x0+x1)/2,(y0+y1)/2).slot2D(max(lx,ly), min(lx,ly), 0 if lx >= ly else 90).extrude(PLATE_T))
    # Wangen: Schrauben von unten, Senkung unten
    cp = [(x, s*(GAP/2+CHEEK_T/2)) for x in CHEEK_SCREWS_X for s in (1,-1)]
    p = p.cut(cq.Workplane("XY").pushPoints(cp).circle(M3_CLEAR/2).extrude(PLATE_T))
    p = p.cut(cq.Workplane("XY").pushPoints(cp).circle(M3_HEAD_D/2).extrude(M3_HEAD_CB))
    # Servohalter: Gewindeeinsaetze von oben
    ip = [(xp + dx, HOLDER_SLOT_Y) for xp in (SERVO_XP, SERVO2_XP) for dx in HOLDER_SLOTS_DX]
    p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_T-5.5).pushPoints(ip).circle(INSERT_HOLE/2).extrude(5.5))
    # V3.7: Einsaetze fuer Haube und Frontabdeckung entfallen (Schultergehaeuse sitzt an den Wangen)
    return p

CHEEK_SCREWS_X = (-15.0, 15.0)
COVER_PTS = [(0.0, 12.0), (15.0, 95.0)]
FRONT_COVER_PTS = [(44.0, -22.0), (44.0, 26.0)]
HOLDER_SLOTS_DX = (4.0, 20.0)     # Langloecher relativ zur Servowelle
HOLDER_SLOT_Y = 6.0

# ---------------------------------------------------------------- Wange
def wange_profil():
    """Kontur in XZ als 2D-Flaeche (konvexe Huelle aus Fuss und Lagerauge)."""
    pts = []
    for x, z in [(-40, PLATE_T), (45, PLATE_T)]:
        pts.append((x, z))
    r = 19.0
    for i in range(0, 360, 5):
        a = math.radians(i); pts.append((XS + r*math.cos(a), ZS + r*math.sin(a)))
    pts += [(-40, PLATE_T + 12), (45, PLATE_T + 12)]
    pts += [(-44, PLATE_T), (-44, 40.0)]    # V3.7: hinterer Schenkel um die Stecker von Servo 2a herum (Stecker bis X -36, Z 34)
    # konvexe Huelle
    pts = sorted(set((round(x,3), round(z,3)) for x, z in pts))
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, up = [], []
    for q in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]

def wange(seite):
    """seite=+1 (rechts, +Y) oder -1 (links, -Y). Gebaut in Welt-Lage."""
    hull = wange_profil()
    # Profil in XZ-Ebene, extrudiert entlang +Y
    w = cq.Workplane("XZ").polyline(hull).close().extrude(-CHEEK_T)   # XZ-Normale ist -Y -> -extrude = +Y
    # Fenster: Kontur 7 mm nach innen versetzt, oberhalb Z 18, ausserhalb Lagerauge
    inner = cq.Workplane("XZ").polyline(hull).close().offset2D(-7).extrude(-CHEEK_T)
    keep = (cq.Workplane("XZ").center(XS, ZS).circle(27).extrude(-CHEEK_T)
            .union(cq.Workplane("XZ").center(0, 0).rect(400, 2*(PLATE_T+12)).extrude(-CHEEK_T)))
    win = inner.cut(keep)
    try:
        win = win.edges("|Y").fillet(4)
    except Exception:
        pass
    w = w.cut(win)
    # Lagersitz (von innen, Y=0 Seite) und Durchgang
    seat = cq.Workplane("XZ").center(XS, ZS).circle(BEARING_PRESS/2).extrude(-BEARING[2])
    lip = cq.Workplane("XZ").center(XS, ZS).circle(BEARING_LIP_D/2).extrude(-CHEEK_T)
    w = w.cut(seat).cut(lip)
    # Gewindeeinsaetze in der Unterkante
    for x in CHEEK_SCREWS_X:
        w = w.cut(cq.Workplane("XY").workplane(offset=PLATE_T).center(x, CHEEK_T/2)
                  .circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))
    # Gewindeeinsaetze auf der Aussenseite fuer die Wangendeckel
    for x, z in COVER_PTS:
        w = w.cut(cq.Workplane("XZ").workplane(offset=-CHEEK_T).center(x, z).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))
    if seite > 0:
        # V3.7: Steckertaschen statt Durchbruch. Die Stecker beider Schulterservos zeigen in die rechte Wange (bis Y 32,2),
        # die Kabel biegen dort um (K3, K4, USB bei Y 35). Taschen POCKET_D tief von innen, zum Fenster hin offen,
        # dahinter bleibt CHEEK_T - POCKET_D volles Material, zum Aussenumriss ein Rand von mindestens POCKET_RIM.
        rim = cq.Workplane("XZ").polyline(hull).close().offset2D(-POCKET_RIM).extrude(-POCKET_D)
        for xp, (dl, dr) in ((SERVO_XP, (5.5, 8.0)), (SERVO2_XP, (8.0, 5.5))):
            x0, x1 = t_conn_x(xp); xc = (x0 + x1)/2
            p = (cq.Workplane("XZ").center(xc + (dr - dl)/2, 24.0).rect(dl + dr, 22.0).extrude(-POCKET_D).edges("|Y").fillet(2.5))
            w = w.cut(p.intersect(rim))
    w = w.translate((0, GAP/2, 0))
    if seite < 0:
        w = w.mirror("XZ")
    return w

POCKET_D, POCKET_RIM = 8.0, 3.0   # Steckertasche: 8 mm tief (Stecker bis Y 32,2, Kabel bei Y 35 + 2,3), Haut 6,5 mm, Rand 3 mm

def t_conn_x(xp=None):
    xp = SERVO_XP if xp is None else xp
    xc = xp + SERVO_SHAFT_OFF + 1.55          # Stecker sitzen bei Servo-x = -1.55
    return xc - 9.5, xc + 9.5

# ---------------------------------------------------------------- Servohalter
HOLDER_TOP = 40.0

# V3.9: Der Halter wird nicht mehr unter dem Servo festgeschraubt (Koepfe lagen im Servo). Eine Schiene mit 45-Grad-Flanken sitzt mit
# 2x M3x8 Senkkopf in den vorhandenen Einsaetzen der Grundplatte, der Halter mit fertigem Servo und Scheibe wird von aussen aufgeschoben.
# Gespannt wird mit 2 Gewindestiften M3x10 in der Aussenwand, die gegen das Schienenende druecken.
RAIL_H, RAIL_W = 3.6, 17.0                 # Hoehe, Breite oben (unten 2*RAIL_H schmaler)
RAIL_X = (15.0, 52.0)                      # vorne; hinten gespiegelt um die Servomitten
LUG_T, STIFT_Y, STIFT_Z = 6.0, (1.0, 11.0), PLATE_T + 2.1

def _aussen(xp): return 1 if xp > 0 else -1

def _schwalbe(y, w, z, z1, u=0.0):
    """Profil mit 0,6 mm senkrechten Kanten unten und oben (keine Schneiden), dazwischen 45 Grad."""
    s = RAIL_H - 1.2; b = w - s
    return [(y - b, z - u), (y + b, z - u), (y + b, z + 0.6), (y + w, z + 0.6 + s), (y + w, z1), (y - w, z1), (y - w, z + 0.6 + s), (y - b, z + 0.6)]

def halterschiene(xp=None):
    xp = SERVO_XP if xp is None else xp
    x0, x1 = RAIL_X if xp > 0 else (-52.0, -18.0)
    y, w, z = HOLDER_SLOT_Y, RAIL_W/2, PLATE_T
    r = (cq.Workplane("YZ").workplane(offset=x0).polyline(_schwalbe(y, w, z, z + RAIL_H)).close().extrude(x1 - x0))
    for dx in HOLDER_SLOTS_DX:
        c = cq.Workplane("XY").workplane(offset=z - 1).center(xp + dx, y)
        r = r.cut(c.circle(M3_CLEAR/2).extrude(10))
        r = r.cut(cq.Workplane("XY").workplane(offset=z + RAIL_H - 1.65).center(xp + dx, y).circle(1.6).workplane(offset=1.65).circle(3.25).loft())
    return r

def servohalter(xp=None, vorne=False):
    xp = SERVO_XP if xp is None else xp
    o = _aussen(xp); xc = xp + SERVO_SHAFT_OFF; hl = SERVO_X/2
    y_w0, y_w1, z0, zs = SERVO_FACE_Y - HOLDER_T, SERVO_FACE_Y, PLATE_T, PLATE_T + HOLDER_FLOOR
    y1 = 22.0
    def bx(a, b, c, d, e, f): a, b = sorted((a, b)); return cq.Workplane("XY").box(b - a, d - c, f - e, centered=False).translate((a, c, e))
    e_in, e_out = xc - o*(hl + 0.4), xc + o*(hl + 0.2)
    xi, xa = e_in - o*4.0, e_out + o*LUG_T
    h = bx(xi, xa, y_w0, y_w1, z0, HOLDER_TOP).union(bx(xi, xa, y_w0, y1, z0, zs))
    for a, b in ((xi, e_in), (e_out, xa)):                    # Stirnwaende innen und aussen
        a, b = sorted((a, b))
        h = h.union(cq.Workplane("YZ").workplane(offset=a).polyline([(y_w1 - 1, zs - 0.5), (y1, zs - 0.5), (y1, zs + 6), (y_w1 - 1, HOLDER_TOP - 2)]).close().extrude(b - a))
    # Nut fuer die Schiene (0,2 Spiel), im Bereich des Servos nach oben offen, aussen geschlossen
    c = 0.2; y, w = HOLDER_SLOT_Y, RAIL_W/2 + c*1.414
    nut = _schwalbe(y, w, z0, zs, 0.01)
    a, b = sorted((xi - o, e_out)); h = h.cut(cq.Workplane("YZ").workplane(offset=a).polyline(nut).close().extrude(b - a))
    for ys in STIFT_Y:                                        # M3x10 Gewindestifte schneiden ins Material (Kernloch 2,7)
        a, b = sorted((e_out - o, xa + o)); h = h.cut(cq.Workplane("YZ").workplane(offset=a).center(ys, STIFT_Z).circle(1.35).extrude(b - a))
    h = h.cut(cq.Workplane("XZ").center(xp, SERVO_ZC).circle(HORN_D/2 + 0.6).extrude(-100, both=True))
    for xs, ys in SERVO_MOUNT:                                # 4x M2x6 Senkkopf DIN 965, buendig: Scheibe laeuft 0,7 mm davor
        p = (xc - xs, SERVO_ZC - ys)
        h = h.cut(cq.Workplane("XZ").center(*p).circle(M2_CLEAR/2).extrude(-100, both=True))
        h = h.cut(cq.Workplane("XZ").workplane(offset=-y_w0 + 0.01).center(*p).circle(2.15).extrude(-0.3))
        h = h.cut(cq.Workplane("XZ").workplane(offset=-y_w0 - 0.28).center(*p).circle(2.15).workplane(offset=-1.0).circle(1.15).loft())
    return h

# ---------------------------------------------------------------- Riemenscheibe klein
BOSS_D, BOSS_L = 19.5, 3.0

def scheibe_klein():
    """Lokal: Achse +Z, z=0 liegt auf der Hornflaeche."""
    od = pd(Z_SMALL) - 0.508
    fl = od + 3.0
    s = cq.Workplane("XY").circle(BOSS_D/2).extrude(BOSS_L)
    s = s.union(cq.Workplane("XY").workplane(offset=BOSS_L).circle(fl/2).extrude(FLANGE_T))
    s = s.union(gt2_teeth(Z_SMALL, TEETH_W).translate((0,0,BOSS_L+FLANGE_T)))
    s = s.union(cq.Workplane("XY").workplane(offset=BOSS_L+FLANGE_T+TEETH_W).circle(fl/2).extrude(FLANGE_T))
    H = BOSS_L + 2*FLANGE_T + TEETH_W
    # Aussparung fuer Kopf der mittleren Hornschraube
    s = s.cut(cq.Workplane("XY").circle(3.4).extrude(HORN_SCREW_HEAD[1] + 0.5))
    # 4 Schrauben auf Lochkreis 14, 45 Grad; 3.4 mm Material unter dem Kopf
    r = HORN_PCD/2/math.sqrt(2)
    hp = [(r,r),(-r,r),(r,-r),(-r,-r)]
    s = s.cut(cq.Workplane("XY").pushPoints(hp).circle(3.2/2).extrude(H))
    s = s.cut(cq.Workplane("XY").workplane(offset=3.4).pushPoints(hp).circle(M3_HEAD_D/2).extrude(H))
    return s, H

def scheibe_klein_welt(xp=None):
    s, H = scheibe_klein()
    return s.val().moved(cq.Location(_pulley_trsf(xp)))

def _pulley_trsf(xp=None):
    """lokal z -> -Y, Ursprung auf Hornflaeche in der Servowelle."""
    xp = SERVO_XP if xp is None else xp
    t = gp_Trsf()
    t.SetValues(1, 0, 0, xp,
                0, 0, -1, Y_HORN,
                0, 1, 0, SERVO_ZC)
    return t

# ---------------------------------------------------------------- Dummies fuer Pruefung
def dummies():
    d = {}
    d["servo"] = cq.importers.importStep("servo.step").val().moved(servo_to_world())
    d["welle"] = cq.Workplane("XZ").center(XS, ZS).circle(SHAFT_D/2).extrude(40, both=True).val()
    ring = lambda y0: (cq.Workplane("XZ").workplane(offset=-y0).center(XS, ZS)
                       .circle(BEARING[1]/2).circle(BEARING[0]/2).extrude(-BEARING[2])).val()
    d["lager_r"] = ring(GAP/2)
    d["lager_l"] = ring(-GAP/2 - BEARING[2])
    # Oberarm-Nabe (Platzhalter fuer Teil 2) mit grosser Scheibe 120Z in der Riemenebene
    yb0 = Y_HORN - BOSS_L - FLANGE_T           # Zahnbereich klein: von yb0 bis yb0-TEETH_W
    big = gt2_teeth(Z_BIG, TEETH_W).val().moved(cq.Location(gp_Trsf())).translate(cq.Vector(0,0,0))
    t = gp_Trsf(); t.SetValues(1,0,0,XS, 0,0,-1,yb0, 0,1,0,ZS)
    d["scheibe_gross"] = big.moved(cq.Location(t))
    hub = cq.Workplane("XZ").workplane(offset=-(yb0)).center(XS, ZS).circle(22).extrude(-(GAP/2 - 0.5 - yb0)).val()
    d["nabe"] = hub
    return d
