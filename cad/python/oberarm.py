"""Oberarm: zwei gleiche Haelften T2-5 (Rahmen: Gelenkachse = Y-Achse, Rohr nach +X), Verbinder T2-6, Kappe T2-7."""
from arm import *
from raeder import GEAR_SCREWS, BORE

AW = 2.4                                    # Wand
AZ = 22.0                                   # halbe Rohrhoehe
X_END = L1/2 - 0.2                          # 0,2 mm Fuge je Haelfte
T_MOUNT = 4.0                               # Anlageplatte am Zahnrad
OPEN_R = 25.0                               # Montageoeffnung unter der Kappe
KONT = [(0.0, 0.0, R_ARM), (60.0, AZ - 7.0, 7.0), (60.0, -AZ + 7.0, 7.0)]
def _aussen(y0, y1, off=0.0):
    a = prisma_y(KONT, y0, y1, off)
    r = prisma_y([(40.0, AZ - 7.0, 7.0), (40.0, -AZ + 7.0, 7.0), (X_END + 30, AZ - 7.0, 7.0), (X_END + 30, -AZ + 7.0, 7.0)], y0, y1, off)
    return a.union(r)
C_AUS = 10.0 + 2*AW - AW*math.sqrt(2)        # Aussenschraege parallel zur inneren, Wand bleibt 2,4 mm
def _schraeg_aussen(q):
    """Schneidkoerper fuer die 45-Grad-Aussenkante (Aussenflaeche), laeuft zum Gelenkkopf hin aus."""
    def dr(c, x): return cq.Wire.makePolygon([cq.Vector(x, Y_A1 - 2, q*(AZ - c - 2)), cq.Vector(x, Y_A1 - 2, q*(AZ + 12)), cq.Vector(x, Y_A1 + c + 12, q*(AZ + 12))], close=True)
    a, b, d = dr(-4.0, 36.0), dr(C_AUS, 66.0), dr(C_AUS, 200.0)
    return cq.Workplane(obj=cq.Solid.makeLoft([a, b], True).fuse(cq.Solid.makeLoft([b, d], True)))
MUFFE_L = 84.0
SCR_X = (L1/2 - 12.0, L1/2 - 30.0)          # Verbinderschrauben je Haelfte (von oben und unten)
Y_M = -58.5                                  # Lage der Verbinderschrauben (2,5 neben der Mitte, Platz fuer die Schraegen)
SCHR = 10.0                                  # 45-Grad-Schraege innen: Decke wird beim Druck nur noch 19 statt 39 mm ueberbrueckt
def _dach(z, y):
    """Koerper unterhalb der beiden 45-Grad-Schraegen; z = halbe Innenhoehe, y = Innenflaeche der Decke."""
    a, b = z - SCHR, 45.0
    return cq.Workplane("YZ").workplane(offset=-200).polyline([(y - 1, a - 1), (y - 1, -a + 1), (y + b - a, -b), (0, -b), (0, b), (y + b - a, b)]).close().extrude(500)

def haelfte():
    o = _aussen(Y_A1, Y_A0).intersect(box(-60, X_END, -100, 0, -60, 60))
    o = o.faces("<Y").edges().fillet(3.0)
    for q in (1, -1): o = o.cut(_schraeg_aussen(q))
    i = _aussen(Y_A1 + AW, Y_A0 - AW, -AW)
    i = i.cut(cyl_y(0, 0, 40, Y_A0 - T_MOUNT, Y_A0 + 1).intersect(box(-60, 32, -100, 0, -60, 60)))       # Anlageplatte dicker
    h = o.cut(i.intersect(box(-60, X_END + 1, -100, 0, -60, 60)).intersect(_dach(AZ - AW, Y_A1 + AW)))
    # Uebergang Anlageplatte -> Rohrwand bleibt als Stufe innen; Kabelbohrung, Schrauben, Montageoeffnung
    h = h.cut(cyl_y(0, 0, BORE + 1.0, Y_A0 - T_MOUNT - 1, Y_A0 + 1))
    for x, z in GEAR_SCREWS: h = h.cut(cyl_y(x, z, M3_CLEAR/2, Y_A0 - 10, Y_A0 + 1))
    h = h.cut(cyl_y(0, 0, OPEN_R, Y_A1 - 1, Y_A0 - T_MOUNT))
    # Senkungen fuer die Verbinderschrauben: oben und unten eben angesenkt
    for x in SCR_X:
        for s in (1, -1):
            h = h.cut(cyl_z(x, Y_M, M3_CLEAR/2, *sorted((s*10, s*40))))
    return h

def verbinder():
    f = 0.15                                # Luft je Seite
    r = [(-MUFFE_L/2 + 0.0, AZ - 7.0, 7.0 - AW - f + 0.0)]
    k = [(x, z, 7.0 - AW - f) for x in (-MUFFE_L/2 + 5, MUFFE_L/2 - 5) for z in (AZ - 7.0, -AZ + 7.0)]
    y0, y1 = Y_A1 + AW + 0.5, Y_A0 - AW - f       # 0,5 Luft zur ueberbrueckten Decke und zu den Schraegen, falls sie durchhaengt
    a = prisma_y([(-MUFFE_L/2 + 1.5, AZ - 4.05, 1.5), (-MUFFE_L/2 + 1.5, -AZ + 4.05, 1.5), (MUFFE_L/2 - 1.5, AZ - 4.05, 1.5), (MUFFE_L/2 - 1.5, -AZ + 4.05, 1.5)], y0, y1)
    zi = AZ - 7.0 + 4.45                    # Aussenkante 19,45
    i = box(-MUFFE_L/2 - 1, MUFFE_L/2 + 1, y0 + 2.2, y1 - 2.2, -zi + 2.2, zi - 2.2)
    m = a.intersect(_dach(zi, y0)).cut(i.intersect(_dach(zi - 2.2, y0 + 2.2)))
    for x in SCR_X:
        for sx in (1, -1):
            xx = sx*(L1/2 - x)
            for s in (1, -1):
                d = box(xx - 4.6, xx + 4.6, Y_M - 4.6, Y_M + 4.6, *sorted((s*(zi - 7.6), s*(zi - 1)))).union(cq.Workplane("XZ").workplane(offset=-Y_M - 4.6).polyline([(xx - 4.5, s*(zi - 7.6)), (xx - 4.5, s*(zi - 1)), (xx - 11.1, s*(zi - 1))]).close().extrude(9.2))
                m = m.union(d).cut(einsatz_z(xx, Y_M, s*zi, -s, 8.5))
    return m
Z_SCR = AZ                                  # Kopfauflage der Verbinderschrauben

def kappe_arm():
    """Klemmdeckel in der Montageoeffnung (Rahmen Oberarmende)."""
    k = cyl_y(0, 0, R_ARM - 1.0, Y_A1 - 3.0, Y_A1).edges("<Y").fillet(1.6)
    ring = cyl_y(0, 0, OPEN_R - 0.12, Y_A1 - 0.1, Y_A1 + 4.0).cut(cyl_y(0, 0, OPEN_R - 2.2, -100, 0))
    k = k.cut(cyl_y(0, 0, OPEN_R - 4.0, Y_A1 - 0.8, Y_A1 + 1))
    for a in range(0, 180, 45): ring = ring.cut(cq.Workplane(obj=box(-40, 40, Y_A1 + 0.6, 0, -1.5, 1.5).val().rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), a)))
    return k.union(ring)

def ellbogen_lage(): return mul(T_tr(L1, 0, 0), T_roty(math.pi))      # zweite Haelfte im Oberarmrahmen

if __name__ == "__main__":
    for n, f in (("haelfte", haelfte), ("verbinder", verbinder), ("kappe_arm", kappe_arm)):
        s = f(); b = s.val().BoundingBox(); print(n, s.val().isValid(), len(s.solids().vals()), round(s.val().Volume()/1000, 1), "cm3", [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)])
    a, m = haelfte().val(), verbinder().translate((L1/2, 0, 0)).val(); b = place(a, ellbogen_lage())
    print("Haelfte/Verbinder", round(a.intersect(m).Volume(), 2), round(b.intersect(m).Volume(), 2), "Haelften", round(a.intersect(b).Volume(), 2), "Kappe", round(kappe_arm().val().intersect(a).Volume(), 2))
