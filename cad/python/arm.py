"""Teile 2-4: Oberarm, Ellbogen, Unterarm, Handgelenk, Greifer.
Jedes Glied ist in seinem lokalen Rahmen modelliert: Ursprung = Gelenkachse (lokale Y-Achse),
+X zeigt entlang des Glieds, Z senkrecht dazu in der Armebene."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from gt2 import gt2_teeth

SERVO = None
def servo_solid():
    global SERVO
    if SERVO is None:
        SERVO = cq.importers.importStep("servo.step").val()
    return SERVO

# Servo-Lage in einem Gelenk: Servo-x -> +X, Servo-y -> +Z, Servo-z (Welle) -> -Y,
# Welle bei (xj, 0, 0), Gehaeusemitte bei Y = 0.
def joint_servo_trsf(xj):
    t = gp_Trsf()
    t.SetValues(1, 0, 0, xj - SERVO_SHAFT_OFF,
                0, 0, -1, Z_MID,
                0, 1, 0, 0)
    return t

Y_HORNFACE = Z_MID - HORN_FACE            # -18.1
Y_CASETOP = Z_MID - SERVO_CASE_TOP        # -16.4
Y_CASEBOT = Z_MID - (-15.8)               # +16.4
Y_IDLER = Z_MID - IDLER_FACE              # +18.3
HOLDER_PLATE = 4.0
Y_PLATE_OUT = Y_CASETOP - HOLDER_PLATE    # -20.4
GAP_ROT = 0.8                             # Luft zwischen festem und drehendem Teil
Y_PRONG_IN_H = Y_PLATE_OUT - GAP_ROT      # -21.2 (Hornseite, Innenflaeche Gabel)
PRONG_T = 5.0
Y_PRONG_OUT_H = Y_PRONG_IN_H - PRONG_T    # -26.2
Y_PRONG_IN_I = Y_IDLER + STANDOFF         # 32.4
Y_PRONG_OUT_I = Y_PRONG_IN_I + PRONG_T    # 37.4

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))

def cyl_y(x, z, r, y0, y1):
    return cq.Workplane("XZ").workplane(offset=-y0).center(x, z).circle(r).extrude(-(y1-y0))

def holes_y(pts, d, y0, y1):
    w = cq.Workplane("XZ").workplane(offset=-y0).pushPoints(pts).circle(d/2).extrude(-(y1-y0))
    return w

def horn_pts(xj=0.0):
    r = HORN_PCD/2/math.sqrt(2)
    return [(xj+r, r), (xj-r, r), (xj+r, -r), (xj-r, -r)]

def hex_pocket_y(x, z, y0, depth):
    """Sechskantaussparung fuer Mutter ISO 4032 M3, Achse Y, von y0 in +Y-Richtung."""
    return (cq.Workplane("XZ").workplane(offset=-y0).center(x, z)
            .polygon(6, (M3_NUT_SW + 0.3)/math.cos(math.radians(30))).extrude(-depth))

# ------------------------------------------------------------------ Gelenkhalter (Ellbogen, Handgelenk)
def halter(xj):
    """Haelt den Gelenkservo am Ende eines Rohrs. Welle bei (xj,0,0), Rohr kommt von -X."""
    zr = SERVO_Y/2 + 0.3
    plate = box(xj-40, xj+13, Y_PLATE_OUT, Y_CASETOP, -zr-4, zr+4)
    rib_t = box(xj-38, xj+10, Y_PLATE_OUT, Y_CASEBOT-0.4, zr, zr+4)
    rib_b = box(xj-38, xj+10, Y_PLATE_OUT, Y_CASEBOT-0.4, -zr-4, -zr)
    sock = box(xj-82, xj-38, Y_PLATE_OUT, 12.5, -zr-4, zr+4)
    h = plate.union(rib_t).union(rib_b).union(sock)
    # Rohraufnahme (offen nach -X), Tiefe SOCKET_DEPTH
    h = h.cut(box(xj-83, xj-82+SOCKET_DEPTH, -TUBE_FIT/2, TUBE_FIT/2, -TUBE_FIT/2, TUBE_FIT/2))
    # Querbolzen M3 durch Rohr (Rohr Ø3,4 bohren), Mutter in Sechskanttasche
    xp = xj - 82 + SOCKET_DEPTH/2
    h = h.cut(holes_y([(xp, 0)], M3_CLEAR, Y_PLATE_OUT-1, 13))
    h = h.cut(cyl_y(xp, 0, M3_HEAD_D/2, Y_PLATE_OUT-1, Y_PLATE_OUT+M3_HEAD_CB))
    h = h.cut(hex_pocket_y(xp, 0, 12.5-M3_NUT_H-0.2, M3_NUT_H+1))
    # Hornloch und M2-Befestigung (Senkung aussen)
    h = h.cut(cyl_y(xj, 0, HORN_D/2+1.25, Y_PLATE_OUT-1, Y_CASETOP+1))
    mp = [(xs - SERVO_SHAFT_OFF + xj, ys) for xs, ys in SERVO_MOUNT]
    h = h.cut(holes_y(mp, M2_CLEAR, Y_PLATE_OUT-1, Y_CASETOP+1))
    h = h.cut(holes_y(mp, M2_HEAD_D, Y_PLATE_OUT-1, Y_PLATE_OUT+M2_HEAD_CB))
    return h

# ------------------------------------------------------------------ Gabel (am Horn + Gegenlager)
def _prong_profile(xc, y0, y1):
    return (cq.Workplane("XZ").workplane(offset=-y0).circle(13).extrude(-(y1-y0))
            .union(box(0, xc, y0, y1, -11, 11)))

def gabel_horn(xc, socket=None):
    """Hornseitige Gabelhaelfte (Y<0). xc: Beginn Quersteg. socket=(x0,x1) Rohrhaelfte."""
    g = cyl_y(0, 0, 19.5/2, Y_PRONG_IN_H, Y_HORNFACE)                  # Nabe in die Halterplatte
    g = g.union(_prong_profile(xc, Y_PRONG_OUT_H, Y_PRONG_IN_H))
    g = g.union(box(xc, xc+12, Y_PRONG_OUT_H, 0, -11, 11))
    if socket:
        g = g.union(box(socket[0], socket[1], -12.5, 0, -12.5, 12.5))
        g = g.cut(box(socket[0]+SOCKET_DEPTH*0 + (socket[1]-socket[0]-SOCKET_DEPTH), socket[1]+1,
                      -TUBE_FIT/2, 0.01, -TUBE_FIT/2, TUBE_FIT/2))
    # Hornschrauben: 3,4 mm unter dem Kopf (M3x5)
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y_PRONG_OUT_H-1, Y_HORNFACE+0.1))
    cb = (Y_HORNFACE - Y_PRONG_OUT_H) - 3.4
    g = g.cut(holes_y(hp, M3_HEAD_D, Y_PRONG_OUT_H-1, Y_PRONG_OUT_H+cb))
    g = g.cut(cyl_y(0, 0, 3.4, Y_HORNFACE-HORN_SCREW_HEAD[1]-0.5, Y_HORNFACE+0.1))  # Kopf mittlere Hornschraube
    g = g.cut(_joint_screws(xc, socket, "h"))
    return g

def gabel_idler(xc, socket=None):
    g = cyl_y(0, 0, 10, Y_IDLER, Y_PRONG_IN_I)
    g = g.union(_prong_profile(xc, Y_PRONG_IN_I, Y_PRONG_OUT_I))
    g = g.union(box(xc, xc+12, 0, Y_PRONG_OUT_I, -11, 11))
    if socket:
        g = g.union(box(socket[0], socket[1], 0, 12.5, -12.5, 12.5))
        g = g.cut(box(socket[1]-SOCKET_DEPTH, socket[1]+1, -0.01, TUBE_FIT/2, -TUBE_FIT/2, TUBE_FIT/2))
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y_IDLER-0.1, Y_PRONG_OUT_I+1))
    under = 14.4                      # M3x16, 1,6 mm im Gegenlager
    g = g.cut(holes_y(hp, M3_HEAD_D, Y_IDLER+under, Y_PRONG_OUT_I+1))
    g = g.cut(cyl_y(0, 0, 3.4, Y_IDLER-0.1, Y_IDLER+1.0))
    g = g.cut(_joint_screws(xc, socket, "i"))
    return g

def _joint_pts(xc, socket):
    pts = [(xc+6, 6.0), (xc+6, -6.0)]
    if socket:
        pts += [(socket[1]-8, 10.0), (socket[1]-8, -10.0), (socket[0]+8, 10.0), (socket[0]+8, -10.0)]
    return pts

def _joint_screws(xc, socket, side):
    """Verbindung der Gabelhaelften: M3 von der Hornseite in Gewindeeinsaetze der Gegenlagerhaelfte
    (Einsatz in der Trennflaeche Y = 0). Quersteg: M3x20 mit tiefer Senkung, Rohraufnahme: M3x16."""
    pts = _joint_pts(xc, socket)
    cross, sock = pts[:2], pts[2:]
    if side == "h":
        c = holes_y(pts, M3_CLEAR, -30, 0.1)
        c = c.union(holes_y(cross, M3_HEAD_D, Y_PRONG_OUT_H-1, -20.0+4.0))     # 16 mm unter dem Kopf -> M3x20
        if sock:
            c = c.union(holes_y(sock, M3_HEAD_D, -13.5, -12.5+M3_HEAD_CB))       # 9,1 mm unter dem Kopf -> M3x16
    else:
        c = holes_y(pts, INSERT_HOLE, -0.1, INSERT_DEPTH)
        c = c.union(holes_y(pts, 3.2, -0.1, INSERT_DEPTH + 3))
    return c

# ------------------------------------------------------------------ Oberarm-Nabe (Schulter)
def oberarm_nabe():
    yb0 = -16.0 - 0.0
    # Zahnkranz 120Z in der Riemenebene (Y -26..-16), wie Teil 1
    from teil1_schulter import Y_HORN, BOSS_L
    y_t0 = Y_HORN - BOSS_L - FLANGE_T          # -16.0
    t = gt2_teeth(Z_BIG, TEETH_W)              # Achse Z von 0..10
    tr = gp_Trsf(); tr.SetValues(1,0,0,0, 0,0,-1,y_t0, 0,1,0,0)
    ring = cq.Workplane("XY").add(t.val().moved(cq.Location(tr)))
    # Erleichterungsloecher im Zahnkranz
    ring = ring.cut(cq.Workplane("XZ").workplane(offset=-(y_t0-TEETH_W-1))
                    .polarArray(29, 22.5, 360, 8).circle(5.5).extrude(-(TEETH_W+2)))
    drum = cyl_y(0, 0, 22, -GAP/2+0.5, GAP/2-0.5)
    boss = cyl_y(0, 0, 5.8, -GAP/2 + 0.5, GAP/2)         # Anlage nur am Innenring (608); V3.5: auf der Druckseite (-Y) Passscheibe 8x14x0,5 statt Bund
    sock = box(12, 22+SOCKET_DEPTH, -12.5, 12.5, -12.5, 12.5)
    n = ring.union(drum).union(boss).union(sock)
    # V3.5 druckgerecht: Bordscheibe unter dem Zahnkranz bis zur Druckebene (Y -29,5), Fuellung unter der Aufnahme
    n = n.union(cyl_y(0, 0, pd(Z_BIG)/2 + 0.3, -GAP/2 + 0.5, y_t0 - TEETH_W + 0.01))
    n = n.union(box(22, 36, y_t0 + 0.0, -12.5, -12.5, 12.5))
    n = n.cut(cq.Workplane("XZ").workplane(offset=GAP/2).polarArray(29, 22.5, 360, 8).circle(5.5).extrude(-(GAP/2 - 0.5 + y_t0 + 0.5))
              .cut(box(10, 70, -40, 0, -14, 14)))
    n = n.cut(box(26, 23+SOCKET_DEPTH, -7.5, 7.5, -7.5, 7.5))                # V3.2c: Kabelkanal statt Rohr
    n = n.cut(box(28, 40, 7.0, 13.0, -6.0, 6.0).edges("|Y").fillet(2.5))          # V3.5: Kabeleinlass rechts (Schlaufe von der Wange)
    n = n.cut(cyl_y(0, 0, SHAFT_HOLE/2, -40, 40))                     # V3.7: Schiebesitz nach Stufentest; Reibahle optional
    # Gewindestifte ISO 4027 M3 auf die Welle (2x), Einsatz von oben
    for y in (-8.0, 12.0):
        n = n.cut(cq.Workplane("XY").workplane(offset=22-INSERT_DEPTH).center(0, y).circle(INSERT_HOLE/2).extrude(INSERT_DEPTH+1))
        n = n.cut(cq.Workplane("XY").workplane(offset=SHAFT_D/2-1).center(0, y).circle(3.2/2).extrude(22))
    # V3.2c: Einsaetze fuer die Traegerschalen (seitlich, X 50, Z +-7)
    for sg in (-1, 1):
        y0, y1 = sorted((sg*12.5, sg*(12.5 - INSERT_DEPTH)))
        n = n.cut(holes_y([(50.0, 7.0), (50.0, -7.0)], INSERT_HOLE, y0 - 0.01, y1 + 0.01))
    return n

# ------------------------------------------------------------------ Greifer
GRIP_XC = 24.0
GS_X, GS_Y = 72.0, 12.0          # Greiferservo-Welle (lokal X, Y)
GP_Z0, GP_Z1 = -15.0, -11.0      # Greiferplatte (Dicke in lokal Z)
GRIP_X = L_GRIP                  # Greifpunkt
GRIP_OPEN_CLOSED = 20.0          # Abstand Backen in Nullstellung

def greifer_servo_trsf():
    """Servo-x -> +X, Servo-y -> -Y, Servo-z -> -Z; Gehaeuse-Oberseite liegt auf der Platte (Z = GP_Z1)."""
    t = gp_Trsf()
    t.SetValues(1, 0, 0, GS_X - SERVO_SHAFT_OFF,
                0, -1, 0, GS_Y,
                0, 0, -1, GP_Z1 + SERVO_CASE_TOP)
    return t

def greiferplatte():
    p = box(GRIP_XC-6, 86, -30, 30, GP_Z0, GP_Z1)
    # fester Finger
    p = p.union(box(80, GRIP_X+12, -16, -8, GP_Z0, GP_Z1))
    p = p.union(box(GRIP_X-12, GRIP_X+12, -GRIP_OPEN_CLOSED/2-4, -GRIP_OPEN_CLOSED/2, GP_Z0-6, 6))
    p = p.union(box(80, GRIP_X-12, -16, -8, GP_Z0-6, GP_Z0))        # Rippe
    # Hornloch, M2-Befestigung (Senkung unten, Backenseite)
    p = p.cut(cq.Workplane("XY").workplane(offset=GP_Z0-1).center(GS_X, GS_Y).circle(HORN_D/2+1.25).extrude(10))
    mp = [(GS_X + xs - SERVO_SHAFT_OFF, GS_Y - ys) for xs, ys in SERVO_MOUNT]
    p = p.cut(cq.Workplane("XY").workplane(offset=GP_Z0-1).pushPoints(mp).circle(M2_CLEAR/2).extrude(10))
    p = p.cut(cq.Workplane("XY").workplane(offset=GP_Z0-1).pushPoints(mp).circle(M2_HEAD_D/2).extrude(1+M2_HEAD_CB))
    # Befestigung am Quersteg der Gabel: 4x M3 in Gewindeeinsaetze der Gabel
    fp = [(GRIP_XC+6, -20.0), (GRIP_XC+6, -12.0), (GRIP_XC+6, 14.0), (GRIP_XC+6, 24.0)]
    p = p.cut(cq.Workplane("XY").workplane(offset=GP_Z0-1).pushPoints(fp).circle(M3_CLEAR/2).extrude(10))
    p = p.cut(cq.Workplane("XY").workplane(offset=GP_Z0-1).pushPoints(fp).circle(M3_HEAD_D/2).extrude(1+M3_HEAD_CB*0.6))
    # V-Nut im Backen
    return p, fp

def greifer_backe():
    """Bewegliche Backe auf dem Greiferservo-Horn (Ebene unter der Platte)."""
    z1 = GP_Z0 - GAP_ROT; z0 = z1 - 5
    hz = GP_Z1 + SERVO_CASE_TOP - HORN_FACE          # Hornflaeche in lokal Z
    b = cq.Workplane("XY").workplane(offset=z1).center(GS_X, GS_Y).circle(19.5/2).extrude(hz - z1)
    arm = (cq.Workplane("XY").workplane(offset=z0)
           .polyline([(GS_X-12, GS_Y+10), (GS_X+8, GS_Y+13), (GRIP_X+12, GRIP_OPEN_CLOSED/2+6),
                      (GRIP_X+12, GRIP_OPEN_CLOSED/2), (GRIP_X-12, GRIP_OPEN_CLOSED/2), (GS_X+10, GS_Y-12),
                      (GS_X-10, GS_Y-12)]).close().extrude(5))
    disc = cq.Workplane("XY").workplane(offset=z0).center(GS_X, GS_Y).circle(13).extrude(5)
    pad = box(GRIP_X-12, GRIP_X+12, GRIP_OPEN_CLOSED/2, GRIP_OPEN_CLOSED/2+4, z0, 6)
    b = b.union(arm).union(disc).union(pad)
    hp = [(GS_X + x, GS_Y + z) for x, z in horn_pts()]
    b = b.cut(cq.Workplane("XY").workplane(offset=z0-1).pushPoints(hp).circle(3.2/2).extrude(30))
    under = 3.4
    b = b.cut(cq.Workplane("XY").workplane(offset=z0-1).pushPoints(hp).circle(M3_HEAD_D/2).extrude(1 + (hz - z0) - under))
    b = b.cut(cq.Workplane("XY").workplane(offset=hz-2.0).center(GS_X, GS_Y).circle(3.4).extrude(3))
    return b

def greifer_gabel_horn():
    g = gabel_horn(GRIP_XC)
    _, fp = greiferplatte()
    return g.cut(cq.Workplane("XY").workplane(offset=-11.01).pushPoints([p for p in fp if p[1] < 0])
                 .circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))

def greifer_gabel_idler():
    g = gabel_idler(GRIP_XC)
    _, fp = greiferplatte()
    return g.cut(cq.Workplane("XY").workplane(offset=-11.01).pushPoints([p for p in fp if p[1] > 0])
                 .circle(INSERT_HOLE/2).extrude(INSERT_DEPTH))

# ------------------------------------------------------------------ Unterarm
FORE_XC = 85.0
FORE_SOCKET = (FORE_XC + 12, FORE_XC + 12 + SOCKET_DEPTH + 4)

def unterarm_horn():  return gabel_horn(FORE_XC, FORE_SOCKET)
def unterarm_idler(): return gabel_idler(FORE_XC, FORE_SOCKET)

# ------------------------------------------------------------------ Rohre
TUBE1_X = (22.0, L1 - 152.0)                                 # V3.2: endet in der Aufnahme des Ellbogenkopfs                     # Oberarm (lokal 1)
TUBE2_X = (FORE_SOCKET[1] - SOCKET_DEPTH, L2 - 82 + SOCKET_DEPTH)  # Unterarm (lokal 2)

def rohr(x0, x1):
    r = box(x0, x1, -TUBE/2, TUBE/2, -TUBE/2, TUBE/2)
    return r.cut(box(x0-1, x1+1, -TUBE/2+1.5, TUBE/2-1.5, -TUBE/2+1.5, TUBE/2-1.5))
