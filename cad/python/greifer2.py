"""Version 3.3: Parallelgreifer mit Ritzel und zwei Zahnstangen, Fin-Ray-Finger aus TPU 95A.
Glied 4 (Ursprung = Stirnflaeche Rollhorn, X nach vorne = Greifrichtung, Finger schliessen in Y).
Greiferservo STS3032 koaxial zur Rollachse, Ritzel m1 z24 auf seinem Horn,
obere Zahnstange traegt den +Y-Finger, untere den -Y-Finger (gegenlaeufig)."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from arm import box, cyl_y
import sts3032 as S
from hand3 import FL_X1, X_ROLL

def trsf(rows):
    t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t

def cyl_x(y, z, r, x0, x1):
    return cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(r).extrude(x1 - x0)

# ---------------- Masse
GS_BOT = FL_X1 + 6.9                       # 19,5: Unterseite Greiferservo
X_EAR = GS_BOT + S.EAR_Z0                  # 40,5: Laschen liegen hier auf
X_HORN = GS_BOT + S.HORN_TOP               # 52,5: Hornflaeche
M, ZP, PW = 1.0, 24, 6.0                   # Ritzel: Modul, Zaehne, Breite
RP = M*ZP/2                                # 12: Teilkreisradius
X_P0, X_P1 = X_HORN + 0.2, X_HORN + 0.2 + PW    # Ritzel / Zahnstangen in X
RACK_TIP, RACK_ROOT, RACK_TOP = RP - M, RP + 1.25*M, 16.5    # Zahnstange (oben), Z
RACK_L = 36.0
HW = 22.5                                  # halbe Gehaeusebreite in Y (Zahnstangen duerfen seitlich herausfahren)
T_DA = 2.4                                 # Dach und Boden der Fuehrung (V3: 1,6)
HZ = RACK_TOP + 0.3 + T_DA                 # 19,2: halbe Gehaeusehoehe in Z
X_BW = (X_EAR + S.EAR_Z1 - S.EAR_Z0, X_EAR + S.EAR_Z1 - S.EAR_Z0 + 2.0)   # Rueckwand der Fuehrung liegt auf den Laschen (V3.8: Lasche 1,4)
X_FW = (X_P1 + 0.4, X_P1 + 2.4)            # Vorderwand mit Schlitzen
X_CAR = (X_FW[1] + 0.2, X_FW[1] + 2.7)     # Backentraeger
X_FB = (X_CAR[1], X_CAR[1] + 4.0)          # Fingerfuss
F_LEN = 32.0                               # Finger: Fuss bis Spitze (V3.3b kuerzer)
F_DEPTH, F_H = 11.0, 14.0                  # Finger: Tiefe in Y, Hoehe in Z
X_TIP = X_FB[1] + F_LEN
GRIP_X = X_FB[1] + 0.45*F_LEN              # Greifpunkt etwa in Fingermitte
GRIP_ZOFF = 0.0
G_POSE = 10.0                              # Darstellung/Pruefung: Finger um eine Figur (Oeffnung 20 mm)
L_GRIP3 = X_ROLL + GRIP_X
G_MIN, G_MAX = 3.0, 20.0                   # halbe Oeffnung (Innenflaeche Finger) zu / auf
TAB_Z = (13.8, 16.5)                       # V4: buendig mit dem Zahnstangenruecken, liegt beim Druck auf

def hub_deg(g):
    """Servowinkel relativ zu 'zu' fuer die halbe Oeffnung g."""
    return math.degrees((g - G_MIN)/RP)

def greifer_servo_trsf():
    """STS3032: z -> +X (Horn nach vorne), x -> +Y (Laengsachse quer), y -> +Z (Welle auf der Rollachse)."""
    return trsf([(0, 0, 1, GS_BOT), (1, 0, 0, -S.SHAFT_X), (0, 1, 0, 0)])

# ---------------- Verzahnung (Evolvente, Eingriffswinkel 20 Grad)
def _involute_gear_pts(m, z, alpha=20.0, n=8):
    """Aussenkontur eines Stirnrads (Evolventenflanken, Fussrundung vereinfacht radial)."""
    rp = m*z/2; rb = rp*math.cos(math.radians(alpha)); ra = rp + m; rf = rp - 1.25*m
    inv = lambda a: math.tan(a) - a
    half = math.pi/(2*z) + inv(math.acos(rb/rp))
    th = lambda r: half - inv(math.acos(min(1.0, rb/r)))
    r0 = max(rb, rf)
    rs = [r0 + (ra - r0)*i/n for i in range(n + 1)]
    pts = []
    for k in range(z):
        c = 2*math.pi*k/z
        pts.append((rf, c - math.pi/z))
        if rf < rb: pts.append((rf, c - th(rb)))
        pts += [(r, c - th(r)) for r in rs]
        pts += [(r, c + th(r)) for r in reversed(rs)]
        if rf < rb: pts.append((rf, c + th(rb)))
    return [(r*math.cos(t), r*math.sin(t)) for r, t in pts]

def ritzel():
    """Ritzel m1 z24, Breite 6, auf das Horn des Greiferservos (2x M2 auf r = 6,05, Zugang durch die Vorderwand)."""
    pts = _involute_gear_pts(M, ZP)
    g = (cq.Workplane("YZ").workplane(offset=X_P0).polyline([(y, z) for y, z in pts]).close().extrude(PW))
    hp = [(x, 0) for x, _ in S.HORN_HOLES]                                   # Hornloecher Y +-6,05 (V3.8c gemessen)
    g = g.cut(cq.Workplane("YZ").workplane(offset=X_P0 - 1).pushPoints(hp).circle(M2_CLEAR/2).extrude(PW + 2))
    g = g.cut(cq.Workplane("YZ").workplane(offset=X_P1 - M2_HEAD_CB).pushPoints(hp).circle(M2_HEAD_D/2).extrude(5))
    g = g.cut(cyl_x(0, 0, 3.0, X_P0 - 1, X_P0 + S.HORN_SCREW_HEAD[1] + 0.5))
    g = g.cut(cyl_x(0, 0, 1.6, X_P0 - 1, X_P1 + 1))                       # Zugang Mittelschraube
    return g

def _rack_teeth_xs(y0, y1):
    p = math.pi*M; n0 = math.floor(y0/p) - 1; n1 = math.ceil(y1/p) + 1
    return [k*p for k in range(n0, n1 + 1)]

def zahnstange(g=G_MIN):
    """Obere Zahnstange (Zaehne nach unten, -Z) mit Backentraeger fuer den +Y-Finger, Stellung g.
    Die untere Zahnstange ist dasselbe Teil, um die X-Achse gedreht."""
    y1 = g + F_DEPTH/2 + 3.0; y0 = y1 - RACK_L
    r = box(X_P0 + 0.1, X_P1 - 0.1, y0, y1, RACK_ROOT, RACK_TOP)
    # Zaehne: Trapez, Flanken 20 Grad, Zahnluecke mittig auf y = 0 bei g = G_MIN, mitlaufend mit g
    s = g - G_MIN
    ta = math.tan(math.radians(20))
    w_pitch = math.pi*M/2
    for yc in _rack_teeth_xs(y0 - s, y1 - s):
        c = yc + s + math.pi*M/2
        if c - w_pitch < y0 or c + w_pitch > y1: continue
        h_add, h_ded = M, 1.25*M
        top = w_pitch/2 - h_add*ta; bot = w_pitch/2 + h_ded*ta
        tooth = (cq.Workplane("YZ").workplane(offset=X_P0 + 0.1)
                 .polyline([(c - bot, RACK_ROOT), (c - top, RACK_TIP), (c + top, RACK_TIP), (c + bot, RACK_ROOT)]).close()
                 .extrude(PW - 0.2))
        r = r.union(tooth)
    # Lasche durch den Schlitz der Vorderwand + Backentraeger
    tab = box(X_P1 - 0.2, X_CAR[0] + 0.01, y1 - 6.0, y1, *TAB_Z)
    car = box(*X_CAR, g, g + F_DEPTH, -F_H/2, TAB_Z[1])
    r = r.union(tab).union(car)
    # Zapfen fuer den TPU-Finger
    for z in (-4.0, 4.0):
        r = r.union(cyl_x(g + F_DEPTH/2, z, 2.0, X_CAR[1] - 0.01, X_CAR[1] + 3.5))
    return r

def finger(g=G_MIN):
    """Fin-Ray-Finger (TPU 95A) fuer die +Y-Seite, Innenflaeche bei Y = g. Der -Y-Finger ist dasselbe Teil, gedreht."""
    x0, x1 = X_FB; xt = X_TIP
    fuss = box(x0, x1, g, g + F_DEPTH, -F_H/2, F_H/2)
    tip_y = g + 1.5
    outer = (cq.Workplane("XY").workplane(offset=-F_H/2)
             .polyline([(x1 - 0.01, g), (xt, g), (xt, tip_y), (x1 - 0.01, g + F_DEPTH)]).close().extrude(F_H))
    t_in, t_out, t_rib = 1.2, 1.4, 1.0
    # Innenraum: Dreieck um die Wandstaerken verkleinert
    inner = (cq.Workplane("XY").workplane(offset=-F_H/2 - 1)
             .polyline([(x1 + 1.2, g + t_in), (xt - 6.0, g + t_in), (x1 + 1.2, g + F_DEPTH - t_out - 1.0)]).close().extrude(F_H + 2))
    f = fuss.union(outer.cut(inner))
    # Querrippen, zum Fuss hin geneigt (typisch Fin Ray)
    for k in range(1, 6):
        xa = x1 + k*(xt - x1 - 4)/6.0
        rib = (cq.Workplane("XY").workplane(offset=-F_H/2)
               .polyline([(xa, g), (xa + t_rib, g), (xa - 3.0 + t_rib, g + F_DEPTH), (xa - 3.0, g + F_DEPTH)]).close().extrude(F_H))
        f = f.union(rib.intersect(outer))
    # Riffelung der Kontaktflaeche (Rillen 0,4 mm)
    for k in range(int((xt - x1 - 6)/2.0)):
        f = f.cut(box(x1 + 3 + 2.0*k, x1 + 3 + 2.0*k + 0.8, g - 0.1, g + 0.4, -F_H/2 - 1, F_H/2 + 1))
    # Bohrungen fuer die Zapfen (TPU wird aufgepresst, Bohrung 3,8 auf Zapfen 4,0)
    for z in (-4.0, 4.0):
        f = f.cut(cyl_x(g + F_DEPTH/2, z, 1.9, x0 - 0.1, x0 + 3.6))
    return f

# ---------------- Gehaeuse
SB_Y = (-S.SHAFT_X - S.BODY_L/2, -S.SHAFT_X + S.BODY_L/2)      # Servokoerper in Y (-17,2 .. 6,0)
SB_Z = S.BODY_W/2                                                # Servokoerper in Z (+-6,05)
EAR_Y = [-S.SHAFT_X + s*S.EAR_HOLE_X for s in (1, -1)]           # Laschenbohrungen Y (8,1 / -19,9)
EAR_PTS = [(-S.SHAFT_X + hx, hy) for hx, hy in S.EAR_HOLES]       # V3.8b: 4 Loecher (Y, Z), Z +-3,6

def greifer_basis():
    """Anschraubscheibe am Rollflansch + Wiege fuer den Greiferservo + Laschenplatte."""
    b = cyl_x(0, 0, 11.6, FL_X1, GS_BOT - 0.2)
    ip = [(s*6.0, 0.0) for s in (1, -1)]                                       # 2x M3x10 in die Einsaetze des Rollflanschs
    for y, z in ip:
        b = b.cut(cyl_x(y, z, M3_CLEAR/2, FL_X1 - 0.1, GS_BOT))
        b = b.cut(cyl_x(y, z, M3_HEAD_D/2, GS_BOT - 0.2 - M3_HEAD_CB, GS_BOT))
    wz = SB_Z + 0.3
    for sg in (1, -1):                                                         # Wangen der Wiege oben/unten
        # Umriss mit 45-Grad-Schraegen: beginnt auf der Scheibe und traegt die Laschenplatte, nichts startet beim Druck in der Luft
        ya, yb, x0, xp = SB_Y[0] - 5.8, SB_Y[1] + 6.0, FL_X1 + 1, X_EAR - 3.0
        U = [(x0, -7.4), (x0, SB_Y[1] + 1), (xp - (yb - SB_Y[1] - 1), SB_Y[1] + 1), (xp, yb), (X_EAR, yb), (X_EAR, ya), (xp, ya), (xp + ya + 7.4, -7.4)]
        za, zb = sorted((sg*wz, sg*(wz + 2.4)))
        b = b.union(cq.Workplane("XY").workplane(offset=za).polyline(U).close().extrude(zb - za))
    plate = box(X_EAR - 3.0, X_EAR, SB_Y[0] - 5.8, SB_Y[1] + 6.0, -wz - 2.4, wz + 2.4)
    plate = plate.cut(box(X_EAR - 4, X_EAR + 1, SB_Y[0] - 0.3, SB_Y[1] + 0.3, -wz, wz))
    for y, z in EAR_PTS:
        plate = plate.cut(cyl_x(y, z, 0.9, X_EAR - 4, X_EAR + 1))                # Vorbohrung ST2,2 (4x)
    plate = plate.cut(cyl_x(6.0, 0, 1.65, X_EAR - 4, X_EAR + 1))                 # Durchlass fuer den Schluessel zur Flanschschraube
    return b.union(plate)

def greifer_fuehrung():
    """Gehaeuse um Ritzel und Zahnstangen: Rueckwand auf den Laschen, Fuehrungsleisten, Vorderwand mit Schlitzen."""
    o = box(X_BW[0], X_FW[1], -HW, HW, -HZ, HZ)
    i = box(X_BW[1], X_FW[0], -HW - 1, HW + 1, -HZ + T_DA, HZ - T_DA)
    h = o.cut(i)
    # Fuehrungsleisten hinter den Zahnstangen (ausserhalb des Horns r 10), zuerst vereinigen
    for sg in (1, -1):
        za, zb = sorted((sg*(RACK_ROOT + 0.8), sg*(HZ - T_DA + 0.1)))
        h = h.union(box(X_P0 - 2.0, X_P0 - 0.2, -HW + 1.0, HW - 1.0, za, zb))          # duenne Leiste direkt hinter der Zahnstange
        for yr in (-HW + 1.0, -9.4, 7.4, HW - 3.0):                                   # Stuetzrippen zur Rueckwand
            h = h.union(box(X_BW[1] - 0.01, X_P0 - 0.3, yr, yr + 2.0, za, zb))
            if sg > 0:                                            # oben: Schraege von der Rueckwand her, sonst haengen die Rippen beim Druck frei
                h = h.union(cq.Workplane("XZ").workplane(offset=-yr - 2.0).polyline([(X_BW[1] - 0.01, 6.7), (X_BW[1] - 0.01, za + 0.1), (X_P0 - 0.3, za + 0.1), (X_P0 - 0.3, za - 1.0)]).close().extrude(2.0))
    h = h.cut(box(X_BW[0] - 1, GS_BOT + S.BODY_H + 0.5, SB_Y[0] - 0.3, SB_Y[1] + 0.3, -SB_Z - 0.3, SB_Z + 0.3))   # Servokoerper
    for y, z in EAR_PTS:
        h = h.cut(cyl_x(y, z, 1.2, X_BW[0] - 1, X_BW[1] + 0.5))                    # ST2,2 x 9,5 durch Wand + Lasche (4x)
    # Vorderwand: Schlitze fuer die Laschen, Zugang zu den Ritzelschrauben
    for sg in (1, -1):
        za, zb = sorted((sg*(TAB_Z[0] - 0.4), sg*(TAB_Z[1] + 0.3)))
        ya, yb = sorted((sg*(G_MIN + F_DEPTH/2 - 3.6), sg*(HW + 1)))
        h = h.cut(box(X_FW[0] - 1, X_FW[1] + 1, ya, yb, za, zb))
    h = h.cut(cq.Workplane("YZ").workplane(offset=X_FW[0] - 1).slot2D(2*S.HORN_HOLE_R + 5.2, 5.2).extrude(5))   # V3.8c: Langloch fuer Mittel- und Ritzelschrauben (r 6,05: Stege waren 0,85)
    ez = S.EAR_HOLE_Y + 2.6
    h = h.cut(box(X_FW[0] - 1, X_FW[1] + 1, EAR_Y[0] - 2.4, 10.6, -ez, ez))          # V3.8b: Zugang Laschenschrauben Y +8,1 (2x), bis ins Fenster
    h = h.cut(box(X_FW[0] - 1, X_FW[1] + 1, -HW - 1, EAR_Y[1] + 2.6, -ez, ez))       # V3.8b: Kerbe fuer Laschenschrauben Y -19,9 (2x)
    for sg in (1, -1):                                                              # Erleichterungsfenster
        if sg > 0: h = h.cut(box(X_FW[0] - 1, X_FW[1] + 1, 10.5, HW - 3.0, -9.5, 9.5))
        else:                                                                       # V4: Oberkante unter 45 Grad, sonst beginnt die Ecke beim Druck in der Luft
            zr = HZ - T_DA; P = [(-HW - 1, -ez), (-HW + 3.0, -ez), (-HW + 3.0, -9.5), (-10.5, -9.5), (-10.5, ez), (-10.5 - (zr - ez), zr), (-HW - 1, zr)]
            h = h.cut(cq.Workplane("YZ").workplane(offset=X_FW[0] - 1).polyline(P).close().extrude(X_FW[1] - X_FW[0] + 2))
    h = h.intersect(box(X_BW[0] - 0.1, X_FW[1] + 0.1, -HW - 0.1, HW + 0.1, -HZ, HZ).edges("|X").fillet(2.0))   # Kanten runden; V3.7b: 1,4 statt 4 (Platten sind 1,6 dick)
    return h

def masse_g():
    rho = 1.27e-3
    v = {"basis": greifer_basis().val().Volume(), "fuehrung": greifer_fuehrung().val().Volume(),
         "ritzel": ritzel().val().Volume(), "zahnstange": zahnstange().val().Volume(), "finger": finger().val().Volume()}
    return {k: round(x*rho*(1.0 if k in ("finger", "ritzel", "zahnstange") else 0.6), 1) for k, x in v.items()}

def unten(shape):
    """Dasselbe Teil fuer die untere Zahnstange / den -Y-Finger (180 Grad um X gedreht)."""
    return shape.moved(cq.Location(trsf([(1, 0, 0, 0), (0, -1, 0, 0), (0, 0, -1, 0)])))

def ritzel_gestellt(g=G_POSE):
    """Ritzel in der Drehlage, die zur Oeffnung g passt (Drehung um -X)."""
    from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir
    t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), -math.radians(hub_deg(g)))
    return ritzel().val().moved(cq.Location(t))
