"""V3.7 Teil 5 neu: Schultergehaeuse aus zwei Halbschalen (Trennung Y = 0, wie die Oberarmschalen).
Ersetzt Haube (T5-1), Wangendeckel (T5-2/3) und Frontabdeckung (T5-4).

Form: Seitenansicht = konvexe Huelle aus Sockel und Kreis R 48 um die Schulterachse (oben rund, hinten schraeg),
Draufsicht = Kreis R 70 um die Basisachse (wie Basis/Manschette), Seitenflaechen eben bei Y +-47,5 (buendig mit der Grundplatte).
Alle Aussenkanten gerundet, Wand ueberall gleich dick (Innenform = Aussenform um W versetzt).
Offen bleibt nur ein Schlitz fuer den Oberarm. Riemen, Scheiben, Servos und Wangen liegen innen.
Befestigung: je Haelfte 2x M3x8 Senkkopf seitlich in die vorhandenen Einsaetze der Wangen (COVER_PTS), Steckfalz an der Naht."""
import math, cadquery as cq
from params import *
import teil1_schulter as t1

W = 2.2                 # Wand
Y_OUT = PLATE/2         # 47,5: Seitenflaeche buendig mit der Grundplatte
R_PLAN = 70.0           # Draufsicht: Kreis um die Basisachse (Manschette innen 68,6, Lippe oben bei Z 7)
R_TOP = 48.0            # Seitenansicht: Rundung um die Schulterachse (Zahnkranz r 39,5)
Z_BOT = PLATE_T         # steht auf der Grundplatte
Z_REAR, Z_FRONT = 46.0, 46.0
X_REAR, X_FRONT = -76.0, 66.0
RC_2D = 10.0            # Rundung der Profilecken
R_EDGE = 7.0            # Rundung der Aussenkanten (Seite/Umfang)
ARM = (12.0, 108.0)     # Schlitz: Armwinkel a1 (Arbeitsbereich 18,6..101,6 Grad inkl. Tragehoehe + Luft)
ARM_H = 21.0            # halbe Schlitzhoehe quer zum Arm (Schale 18,8 + 2,2)
ARM_Y = 19.6            # halbe Schlitzbreite (Schale 18,4 + 1,2)
BOSS_D = 10.0
CS_D = 6.4              # Senkung fuer M3-Senkkopf (Kopf 6,0 + Spiel)

def _tangent(P, side):
    """Beruehrpunkt (Winkel, Grad) der Tangente vom Punkt P an den Kreis R_TOP um die Schulterachse."""
    dx, dz = P[0] - t1.XS, P[1] - t1.ZS
    return math.degrees(math.atan2(dz, dx) + side*math.acos(R_TOP/math.hypot(dx, dz)))

def _kreis(a):
    return (t1.XS + R_TOP*math.cos(math.radians(a)), t1.ZS + R_TOP*math.sin(math.radians(a)))

def _kern(r, z_cut):
    """Aussenform um r nach innen versetzt, mit scharfen Kanten (wird anschliessend um r 'aufgeblasen')."""
    zb = -30.0
    af = _tangent((X_FRONT, Z_FRONT), +1); ar = _tangent((X_REAR, Z_REAR), -1) % 360
    wp = (cq.Workplane("XZ").workplane(offset=-(Y_OUT - r)).moveTo(X_REAR, zb).lineTo(X_FRONT, zb).lineTo(X_FRONT, Z_FRONT)
          .lineTo(*_kreis(af)).threePointArc(_kreis((af + ar)/2), _kreis(ar)).lineTo(X_REAR, Z_REAR).close())
    prof = wp.offset2D(-RC_2D).offset2D(RC_2D - r).extrude(2*(Y_OUT - r))
    cyl = cq.Workplane("XY").workplane(offset=-40).circle(R_PLAN - r).extrude(220)
    return prof.intersect(cyl).val()

def _offset(shape, d):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.BRepOffset import BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Arc
    mk = BRepOffsetAPI_MakeOffsetShape()
    mk.PerformByJoin(shape.wrapped, d, 1e-4, BRepOffset_Skin, False, False, GeomAbs_Arc)
    return cq.Shape.cast(mk.Shape())

_K = {}
def huelle_voll(t, z_cut):
    """Aussenform um t nach innen versetzt (t = 0: aussen, t = W: Innenraum); alle Aussenkanten mit R_EDGE - t gerundet."""
    key = (round(t, 3), round(z_cut, 3))
    if key not in _K:
        if "kern" not in _K: _K["kern"] = _kern(R_EDGE, 0)
        body = _offset(_K["kern"], R_EDGE - t)
        body = cq.Solid.makeSolid(body) if body.ShapeType() == "Shell" else body
        _K[key] = cq.Workplane("XY").add(body).intersect(cq.Workplane("XY").workplane(offset=z_cut).rect(400, 400).extrude(300))
    return _K[key]

def _wedge_xz(a0, a1, y0, y1, r=260.0):
    pts = [(t1.XS, t1.ZS)] + [(t1.XS + r*math.cos(math.radians(a)), t1.ZS + r*math.sin(math.radians(a)))
                              for a in [a0 + (a1 - a0)*i/40 for i in range(41)]]
    return cq.Workplane("XZ").workplane(offset=-y0).polyline(pts).close().extrude(-(y1 - y0))

def _strip_xz(a, h, y0, y1, L=260.0):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    nx, nz = -s, c
    P = lambda d, o: (t1.XS + d*c + o*nx, t1.ZS + d*s + o*nz)
    pts = [P(0, -h), P(L, -h), P(L, h), P(0, h)]
    return cq.Workplane("XZ").workplane(offset=-y0).polyline(pts).close().extrude(-(y1 - y0))

def schlitz(extra=0.0):
    """Armschlitz mit radialen Kanten (keine Messerkanten): Winkelbereich der Armachse +- Winkel der halben Schalenhoehe am Innenradius."""
    y = ARM_Y + extra
    d = math.degrees(math.asin((ARM_H + extra)/(R_TOP - W)))
    return _wedge_xz(ARM[0] - d, ARM[1] + d, -y, y)

_C = {}
def schale():
    if "s" not in _C:
        aussen = huelle_voll(0.0, Z_BOT)
        innen = huelle_voll(W, Z_BOT - 5)
        _C["s"] = aussen.cut(innen).cut(schlitz())
    return _C["s"]

def _y_box(y0, y1):
    return cq.Workplane("XY").box(400, y1 - y0, 400, centered=(True, False, True)).translate((0, y0, 0))

def _bosse(seite):
    """Schraubdome von der Wangen-Aussenseite (Y 40) bis an die Seitenwand, M3x8 Senkkopf mit Kopfsenkung aussen."""
    y_ch = GAP/2 + CHEEK_T
    b = None
    for x, z in t1.COVER_PTS:
        d = (cq.Workplane("XZ").workplane(offset=-y_ch).center(x, z).circle(BOSS_D/2).extrude(-(Y_OUT - W + 0.5 - y_ch)))
        b = d if b is None else b.union(d)
    b = b.intersect(cq.Workplane("XY").workplane(offset=Z_BOT).rect(400, 400).extrude(300))
    holes = cq.Workplane("XZ").workplane(offset=-(y_ch - 1)).pushPoints(t1.COVER_PTS).circle(M3_CLEAR/2).extrude(-(Y_OUT - y_ch + 2))
    # V3.7b: Senkschraube M3x8 ISO 10642 (Kopf 6,0, 90 Grad); Wand 2,2 + Dom bis zur Wange = 3,0 mm Material
    cb = None
    for x, z in t1.COVER_PTS:
        c = (cq.Workplane("XZ").workplane(offset=-(Y_OUT - CS_D/2 - 0.1)).center(x, z).circle(0.1)
             .workplane(offset=-(CS_D/2 + 0.6)).circle(CS_D/2 + 0.6).loft())
        cb = c if cb is None else cb.union(c)
    return b, holes.union(cb)

def _falz():
    """Steckfalz an der Naht (an der linken Haelfte): 1,4-mm-Steg innen an der Wand, ragt 4 mm in die rechte Haelfte, 0,2 mm Spiel."""
    a = huelle_voll(W - 0.4, Z_BOT).cut(huelle_voll(W + 1.4, Z_BOT - 5)).intersect(_y_box(-3.0, 0.0))
    b = huelle_voll(W + 0.2, Z_BOT).cut(huelle_voll(W + 1.6, Z_BOT - 5)).intersect(_y_box(-0.01, 4.0))
    return a.union(b).cut(schlitz(1.0))

def halbschale(seite):
    """seite +1: rechts (Y > 0), -1: links (Y < 0, mit Falz)."""
    h = schale().intersect(_y_box(0.0, 60.0))
    b, holes = _bosse(1)
    h = h.union(b).cut(holes)
    if seite < 0:
        h = h.mirror("XZ").union(_falz())
    return h

if __name__ == "__main__":
    import time; t0 = time.time()
    for s in (1, -1):
        h = halbschale(s).val()
        bb = h.BoundingBox()
        print(s, "valid", h.isValid(), "solids", len(h.Solids()), "%.1f cm3" % (h.Volume()/1000),
              "x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
    print("%.1f s" % (time.time() - t0))
