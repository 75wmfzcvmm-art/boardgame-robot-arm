"""Geometrie-Bibliothek V4: Prismen aus Kreis-Huellen, Zahnraeder, Servo, Transformationen."""
import math, functools, numpy as np, cadquery as cq
from scipy.spatial import ConvexHull
from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir, gp_Vec
from params import *

# ---------- Grundkoerper
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))
def _cyl(o, d, r, h): return cq.Workplane(obj=cq.Solid.makeCylinder(r, h, cq.Vector(*o), cq.Vector(*d)))
def cyl_x(y, z, r, x0, x1): return _cyl((x0, y, z), (1, 0, 0), r, x1-x0)
def cyl_y(x, z, r, y0, y1): return _cyl((x, y0, z), (0, 1, 0), r, y1-y0)
def cyl_z(x, y, r, z0, z1): return _cyl((x, y, z0), (0, 0, 1), r, z1-z0)
def kegel(o, d, r0, r1, h): return cq.Workplane(obj=cq.Solid.makeCone(r0, r1, h, cq.Vector(*o), cq.Vector(*d)))
def cone_x(y, z, r0, r1, x0, x1): return kegel((x0, y, z), (1, 0, 0), r0, r1, x1-x0)
def cone_y(x, z, r0, r1, y0, y1): return kegel((x, y0, z), (0, 1, 0), r0, r1, y1-y0)
def cone_z(x, y, r0, r1, z0, z1): return kegel((x, y, z0), (0, 0, 1), r0, r1, z1-z0)
def holes_y(pts, d, y0, y1):
    r = None
    for x, z in pts:
        c = cyl_y(x, z, d/2, y0, y1); r = c if r is None else r.union(c)
    return r

# ---------- konvexe Huelle von Kreisen als exakter Umriss (Boegen + Tangenten)
def huelle(circles, off=0.0):
    """circles: [(u, v, r)]. Liefert [(typ, ...)] gegen den Uhrzeigersinn."""
    C = [(u, v, max(r + off, 0.05)) for u, v, r in circles]
    n = 720; P = []; ID = []
    for k, (u, v, r) in enumerate(C):
        a = np.linspace(0, 2*np.pi, n, endpoint=False)
        P.append(np.c_[u + r*np.cos(a), v + r*np.sin(a)]); ID += [k]*n
    P = np.vstack(P); h = ConvexHull(P).vertices
    seq = []
    for i in h:
        if not seq or seq[-1] != ID[i]: seq.append(ID[i])
    if len(seq) > 1 and seq[0] == seq[-1]: seq.pop()
    if len(seq) == 1: return C[seq[0]], None
    m = len(seq); tan = []
    for i in range(m):                                # aeussere Tangente von Kreis i nach i+1 (ccw: Material links)
        (x1, y1, r1), (x2, y2, r2) = C[seq[i]], C[seq[(i+1) % m]]
        dx, dy = x2-x1, y2-y1; d = math.hypot(dx, dy); th = math.atan2(dy, dx)
        be = math.asin((r1-r2)/d) if d > 1e-9 else 0.0
        nn = th - math.pi/2 + be
        tan.append(((x1 + r1*math.cos(nn), y1 + r1*math.sin(nn)), (x2 + r2*math.cos(nn), y2 + r2*math.sin(nn)), nn))
    return [C[s] for s in seq], tan

def _face(circles, off, plane):
    cs, tan = huelle(circles, off); w = cq.Workplane(plane)
    if tan is None: return w.center(cs[0], cs[1]).circle(cs[2])
    m = len(cs); w = w.moveTo(*tan[0][0])
    for i in range(m):
        w = w.lineTo(*tan[i][1]); (u, v, r) = cs[(i+1) % m]
        a0, a1 = tan[i][2], tan[(i+1) % m][2]
        a1 = a0 + (a1 - a0) % (2*math.pi)
        if a1 - a0 > 1e-4 and r > 0.06:
            am = (a0+a1)/2; w = w.threePointArc((u + r*math.cos(am), v + r*math.sin(am)), tan[(i+1) % m][0])
    return w.close()
def prisma_y(circles, y0, y1, off=0.0):
    """Umriss in XZ, extrudiert von Y0 nach Y1."""
    return _face(circles, off, cq.Plane(origin=(0, y1, 0), xDir=(1, 0, 0), normal=(0, -1, 0))).extrude(y1-y0)
def prisma_y_fase(circles, y0, y1, f):
    """wie prisma_y, Kante bei y1 mit Fase f (als Regelflaeche, unabhaengig von Kantenerkennung)."""
    a = _face(circles, 0.0, cq.Plane(origin=(0, y1 - f, 0), xDir=(1, 0, 0), normal=(0, -1, 0))).wires().vals()[0]
    b = _face(circles, -f, cq.Plane(origin=(0, y1, 0), xDir=(1, 0, 0), normal=(0, -1, 0))).wires().vals()[0]
    return prisma_y(circles, y0, y1 - f + 0.0).union(cq.Workplane(obj=cq.Solid.makeLoft([a, b], True)))
def prisma_x(circles, x0, x1, off=0.0):
    """Umriss in YZ (u = Y, v = Z)."""
    return _face(circles, off, cq.Plane(origin=(x0, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0))).extrude(x1-x0)
def prisma_z(circles, z0, z1, off=0.0):
    return _face(circles, off, cq.Plane(origin=(0, 0, z0), xDir=(1, 0, 0), normal=(0, 0, 1))).extrude(z1-z0)
def rrect(u0, u1, v0, v1, r): return [(u0+r, v0+r, r), (u1-r, v0+r, r), (u1-r, v1-r, r), (u0+r, v1-r, r)]
def loft_x(c0, x0, c1, x1, off=0.0, n=48):
    """Uebergang zwischen zwei Umrissen gleicher Topologie (4 Kreise)."""
    a = _face(c0, off, cq.Plane(origin=(x0, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0))).wires().vals()[0]
    b = _face(c1, off, cq.Plane(origin=(x1, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0))).wires().vals()[0]
    return cq.Workplane(obj=cq.Solid.makeLoft([a, b], True))

# ---------- Verzahnung (Evolvente 20 Grad)
def zahnrad(z, breite, spiel=BACKLASH/2, m=MOD, fase=0.8, kopf=1.0, nf=6):
    """Stirnrad, Achse Z, z = 0..breite, Zahnmitte bei Winkel 0. spiel = Abnahme der Zahndicke im Teilkreis."""
    al = math.radians(20); rp = m*z/2; rb = rp*math.cos(al); ra = rp + kopf*m; rf = rp - 1.25*m
    inv = lambda a: math.tan(a) - a
    half = math.pi/(2*z) - spiel/2/rp + inv(al)
    th = lambda r: half - inv(math.acos(min(1.0, rb/r)))
    r0 = max(rb, rf + 0.15); rs = [r0 + (ra-r0)*i/nf for i in range(nf+1)]
    p = lambda r, t: (r*math.cos(t), r*math.sin(t))
    w = cq.Workplane("XY"); w = w.moveTo(*p(rf, -math.pi/z))
    for k in range(z):
        c = 2*math.pi*k/z
        w = w.lineTo(*p(rf, c - th(r0) - 0.012 if z < 40 else c - th(r0) - 0.004)).lineTo(*p(r0, c - th(r0)))
        w = w.spline([p(r, c - th(r)) for r in rs[1:]], includeCurrent=True)
        w = w.threePointArc(p(ra, c), p(ra, c + th(ra)))
        w = w.spline([p(r, c + th(r)) for r in reversed(rs[:-1])], includeCurrent=True)
        w = w.lineTo(*p(rf, c + th(r0) + 0.012 if z < 40 else c + th(r0) + 0.004))
        if k < z-1: w = w.lineTo(*p(rf, 2*math.pi*(k+1)/z - math.pi/z))
    g = w.close().extrude(breite)
    if fase:                                            # Einlauffase an beiden Stirnseiten, damit sich das Rad seitlich einschieben laesst
        h = m*2.0
        k = (cq.Workplane("XZ").polyline([(0, 0), (ra - fase - 0.2, 0), (ra + 0.3, fase + 0.5), (ra + 0.3, breite - fase - 0.5), (ra - fase - 0.2, breite), (0, breite)]).close()
             .revolve(360, (0, 0, 0), (0, 1, 0)))
        g = g.intersect(k)
    return g

def nach_y(w, x, z, y0, dreh=0.0):
    """Teil mit Achse +Z (z 0..b) auf eine Achse parallel -Y legen: z=0 -> Y=y0, wachsend nach -Y. dreh in Grad (in der XZ-Ebene, X nach Z)."""
    s = w.val() if hasattr(w, "val") else w
    s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), dreh)
    s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)       # z -> -Y, y -> +Z
    return cq.Workplane(obj=s.translate(cq.Vector(x, y0, z)))

# ---------- Transformationen
def T_rotz(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,0,1)), a); return t
def T_rotx(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(1,0,0)), a); return t
def T_roty(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,1,0)), a); return t
def T_tr(x,y,z): t = gp_Trsf(); t.SetTranslation(gp_Vec(x,y,z)); return t
def T_rows(rows): t = gp_Trsf(); t.SetValues(*rows[0], *rows[1], *rows[2]); return t
def mul(*ts):
    r = gp_Trsf()
    for t in ts: r = r.Multiplied(t)
    return r
def val(s): return s.val() if hasattr(s, "val") else s
def place(shape, t): return val(shape).moved(cq.Location(t))
def pt(t, p): q = gp_Pnt(*p).Transformed(t); return (q.X(), q.Y(), q.Z())

# ---------- Servo STS3215
@functools.lru_cache(None)
def servo_solid(): return cq.importers.importStep("Referenz_STS3215_Servo.step").val()
def servo_links(x, z, sx):
    """Horn nach -Y, Welle bei (x, z), Anschraubflaeche bei Y_LI. sx=+1: Gehaeuse liegt in -X-Richtung von der Welle, -1: in +X."""
    # Servo-z -> -Y ; Servo-x -> sx*X ; Servo-y -> ergibt sich (rechtshaendig)
    y0 = Y_LI + PAD_T
    if sx > 0: return T_rows([(1, 0, 0, x - SERVO_SHAFT_OFF), (0, 0, -1, y0), (0, 1, 0, z)])
    return T_rows([(-1, 0, 0, x + SERVO_SHAFT_OFF), (0, 0, -1, y0), (0, -1, 0, z)])

def servo_wandausschnitt(T, wand, kopf=1.6, pocket=1.35):
    """Alles, was in eine Wand der Dicke `wand` vor der Anschraubflaeche geschnitten wird (Servo-Koordinaten, Wand z 15,9..15,9+wand)."""
    z0, z1 = PAD_T, PAD_T + wand
    c = cq.Workplane("XY").workplane(offset=z0 - 1).center(SERVO_SHAFT_OFF, 0).circle(HORN_HOLE/2).extrude(wand + 2)
    c = c.union(cq.Workplane("XY").workplane(offset=z0 - 0.5).center(-9.1, 0).rect(26.6, 14.8).extrude(0.5 + pocket))     # erhabene Mitte
    for x, y in SERVO_MOUNT:
        c = c.union(cq.Workplane("XY").workplane(offset=z0 - 1).center(x, y).circle(M2_CLEAR/2 + 0.05).extrude(wand + 2))
        c = c.union(cq.Workplane("XY").workplane(offset=z1 - kopf).center(x, y).circle(M2_HEAD_D/2).extrude(kopf + 1))
        if x > 0:                                          # Kopfsenkung liegt dicht am Hornloch: Steg entfernen statt 0,5 mm stehen lassen
            c = c.union(cq.Workplane("XY").workplane(offset=z1 - kopf).polyline([(x - 0.5, y - math.copysign(2.15, y)), (x + 1.6, y + math.copysign(1.4, y)), (SERVO_SHAFT_OFF + 1.0, math.copysign(9.0, y)), (SERVO_SHAFT_OFF - 6.0, math.copysign(5.0, y))]).close().extrude(kopf + 1))
    return cq.Workplane(obj=place(c, T))
def schraublage(T, pts, z): return [pt(T, (x, y, z)) for x, y in pts]

def einsatz_y(x, z, y_offen, richtung, tiefe=INSERT_DEPTH + 0.5):
    """Bohrung fuer M3-Einsatz, offen bei y_offen, geht in richtung (+1/-1)."""
    a, b = sorted((y_offen - 0.01*richtung, y_offen + richtung*tiefe)); return cyl_y(x, z, INSERT_HOLE/2, a, b)
def einsatz_z(x, y, z_offen, richtung, tiefe=INSERT_DEPTH + 0.5):
    a, b = sorted((z_offen - 0.01*richtung, z_offen + richtung*tiefe)); return cyl_z(x, y, INSERT_HOLE/2, a, b)
def senk_y(x, z, y_kopf, richtung, tiefe):
    """Kopfsenkung M3: offen bei y_kopf, geht `tiefe` in richtung."""
    a, b = sorted((y_kopf - richtung*1.0, y_kopf + richtung*tiefe)); return cyl_y(x, z, M3_HEAD_D/2, a, b)
def prisma_poly_y(P, y0, y1):
    """Vieleck P = [(x, z), ...] von y0 bis y1."""
    return cq.Workplane("XZ").workplane(offset=-y1).polyline(P).close().extrude(y1 - y0)
def schaecht_z(r, z0, z1):
    """Bohrung r von z0 bis z1 (Achse Z) mit Mittelsaeule und vier Stegen zwischen den Hornschrauben."""
    b = cyl_z(0, 0, r, z0, z1).cut(cyl_z(0, 0, R_KERN, z0 - 1, z1 + 1))
    return b.cut(box(-r - 1, r + 1, -T_KREUZ/2, T_KREUZ/2, z0 - 1, z1 + 1)).cut(box(-T_KREUZ/2, T_KREUZ/2, -r - 1, r + 1, z0 - 1, z1 + 1))
def sitzfase_y(x, z, r, y, richtung):
    """Fase am offenen Rand eines Lagersitzes (offen bei y, Sitz geht in richtung)."""
    f = FASE_SITZ; a = kegel((x, y - 0.01*richtung, z), (0, richtung, 0), r + f + 0.01, r, f + 0.01); return a
def lager(b): return cq.Workplane("XY").circle(b[1]/2).circle(b[0]/2).extrude(b[2]).val()
