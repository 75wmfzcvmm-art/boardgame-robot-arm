"""Basis-Lagerturm T0-6, Drehscheibe T1-1 und Schulterturm T1-2/T1-3 mit Radschutz T1-4 (Weltkoordinaten, J1 = 0)."""
from arm import *
import basis as BA

# ================= T0-6 Lagerturm (auf das Basisgehaeuse T0-1 geschraubt)
FL_T = 5.0
Z_FL = Z_DECK + FL_T                       # 56,1
RIB_ANG = [22.5, 67.5, 112.5, 180.0, 205.0, 247.5, 292.5, 337.5]
WIN_ANG = (140.0, 172.0)                   # Kabelfenster, liegt bei J1 = 0 genau unter dem Fenster der Drehscheibe und ueber dem Fenster in T0-1
WIN_R = (24.2, 36.5)
BASE_IN = [(57.5, 0.0), (0.0, 57.5), (0.0, -57.5)]            # vorhandene Einsaetze in T0-1 (V3.7c)
BASE_THRU = [(-40.675, 40.675), (-40.675, -40.675)]           # hinten durch die Rohre in T0-1, M3x25 mit Mutter
ANSCHLAG_ANG, Z_ANSCHLAG = (122.0, -122.0), 78.0      # J1 stoppt bei etwa +-114 Grad (Software +-110)
def lagerturm():
    t = cyl_z(0, 0, R_BASE, Z_DECK, Z_FL)
    t = t.union(cyl_z(0, 0, 24.6, Z_DECK, Z_TOWER))
    for a in RIB_ANG:                       # Rippen: am Turm hoch, aussen 7 mm, damit das Kabel darueber laufen kann
        rib = (cq.Workplane("XZ").polyline([(22, Z_FL - 0.1), (72.6, Z_FL - 0.1), (72.6, Z_FL + 7), (38, Z_FL + 7), (24.0, 76.0), (22, 76.0)]).close().extrude(1.5, both=True))
        t = t.union(cq.Workplane(obj=rib.val().rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), a)))
    t = t.union(cyl_z(0, 0, R_BASE, Z_FL - 0.1, Z_TOWER - 0.5).cut(cyl_z(0, 0, R_BASE - WALL, Z_FL - 1, 100)))
    t = t.cut(cyl_z(0, 0, SEAT_6806/2, Z_DECK - 1, Z_B0U + 7.0)).cut(cyl_z(0, 0, LIP06, Z_DECK, 80)).cut(cyl_z(0, 0, SEAT_6806/2, Z_B06, 90))   # unteres 6806 von unten, oberes von oben
    t = t.cut(cone_z(0, 0, SEAT_6806/2 + FASE_SITZ + 0.01, SEAT_6806/2, Z_DECK - 0.01, Z_DECK + FASE_SITZ)).cut(cone_z(0, 0, SEAT_6806/2, SEAT_6806/2 + FASE_SITZ + 0.01, Z_TOWER - FASE_SITZ, Z_TOWER + 0.01))
    for a in ANSCHLAG_ANG:                  # Anschlaege J1 (Gegenstueck: Nase unter der Drehscheibe)
        p = box(58.0, 72.6, -4.0, 4.0, Z_FL - 0.1, Z_ANSCHLAG); t = t.union(cq.Workplane(obj=p.val().rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), a)))
    t = t.cut(BA._ring_sector(*WIN_R, *WIN_ANG, Z_DECK - 1, 12.0))
    for x, y in BASE_IN: t = t.cut(cyl_z(x, y, M3_CLEAR/2, Z_DECK - 1, Z_FL + 1)).cut(cyl_z(x, y, M3_HEAD_D/2, Z_DECK + 3.5, Z_FL + 9))
    for x, y in BASE_THRU: t = t.cut(cyl_z(x, y, M3_CLEAR/2, Z_DECK - 1, Z_FL + 1))
    # M2-Koepfe des Basisservos liegen im alten Deck versenkt; hier nur flache Taschen, damit nichts traegt
    for x, y in BA.SERVO_M2: t = t.cut(cyl_z(x, y, 2.6, Z_DECK - 1, Z_DECK + 0.6))
    return t

# ================= T1-1 Drehscheibe mit Koenigszapfen
Z_KEND = Z_HORN1 + 0.25                    # Luft zum Horn; wird beim Einbau gemessen und mit Papier unterlegt, damit die Servowelle nichts traegt
Z_KSEAT = Z_HORN1 + 16.0 - 3.0             # Kopfauflage M3x16 (3 mm im Horn, Horn 2,5 dick)
DISC_SCREWS = [(48.0, -19.0), (48.0, 9.5), (-48.0, -19.0), (-48.0, 9.5), (0.0, -22.0), (14.5, 16.3), (-14.5, 16.3)]
CAB = (-28.0, 12.6, 15.0, 10.4)            # Kabelfenster Drehscheibe/Turm: Mitte X, Y, Breite, Tiefe
AUFL_S = [(-30.0, -56.0), (10.0, -58.0)]     # Schrauben der Armauflage T1-6 (von oben in Einsaetze)
def drehscheibe():
    d = cyl_z(0, 0, R_BASE, Z_DISC, Z_SHELF).edges(">Z").chamfer(0.8)
    d = d.union(cyl_z(0, 0, R_BUND, Z_TOWER, Z_DISC + 0.1)).union(cyl_z(0, 0, J30/2, Z_B06 - 0.4, Z_TOWER + 0.1))
    d = d.union(cyl_z(0, 0, 14.7, 58.6, Z_B06)).union(cyl_z(0, 0, J30/2, Z_B0U - 0.4, 58.7)).union(cyl_z(0, 0, 10.2, Z_KEND, Z_B0U + 0.1))
    d = d.cut(schaecht_z(HORN_HOLE/2, Z_KSEAT, 100))
    for x, y in HORN_XY: d = d.cut(cyl_z(x, y, M3_CLEAR/2 - 0.1, 40, Z_KSEAT - MEMBRAN))
    d = d.cut(cyl_z(0, 0, 3.3, 40, Z_KEND + 2.2))
    d = d.union(box(59.0, 70.5, -5.0, 5.0, 69.0, Z_DISC + 0.1).intersect(cyl_z(0, 0, 70.4, 60, 90)))          # Nase fuer den J1-Anschlag
    for x, y in AUFL_S: d = d.union(cyl_z(x, y, 4.8, 80.5, Z_DISC + 0.1)).cut(einsatz_z(x, y, Z_SHELF, -1, 7.0))
    for x, y in DISC_SCREWS: d = d.cut(cyl_z(x, y, M3_CLEAR/2, 80, 95)).cut(cyl_z(x, y, M3_HEAD_D/2, 80, Z_DISC + 2.6))
    x, y, b, t = CAB
    return d.cut(box(x-b/2, x+b/2, y-t/2, y+t/2, Z_DISC-1, Z_SHELF+1).edges("|Z").fillet(4.0))

# ================= T1-2 / T1-3 Schulterturm
UM = [(0.0, ZS, R_HEAD), (55.9, Z_SHELF + 31.0, 6.0), (-55.9, Z_SHELF + 31.0, 6.0), (59.4, Z_SHELF + 2.5, 2.5), (-59.4, Z_SHELF + 2.5, 2.5)]
POSTS = [(41.0, 135.0), (-41.0, 135.0)]        # innen Halt fuer die rechte Haelfte, aussen fuer den Radschutz
SHELF_X = (-46.0, 46.0)
T_S2, T_S3 = servo_links(SV_A, SV_Z, -1), servo_links(-SV_A, SV_Z, +1)
GUARD = [(0.0, ZS, 45.8), (SV_A, SV_Z, 18.8), (-SV_A, SV_Z, 18.8), (-41.0, 135.0, 7.0), (41.0, 135.0, 7.0)]
GUARD_SCREWS = [(0.0, SV_Z - 4.8)] + POSTS
Y_PO = Y_RI + 0.6                          # Saeulen tauchen 2,6 mm in Zentriertaschen der rechten Haelfte
def tasche(t, x, z):
    """Zentriertasche fuer eine Saeule D 9,2 in der rechten Wand + Durchgangsloch."""
    return t.union(cyl_y(x, z, 7.4, Y_RI - 2.0, Y_RI + 0.1)).cut(cyl_y(x, z, 4.8, Y_RI - 3, Y_PO + 0.15)).cut(cyl_y(x, z, M3_CLEAR/2, 10, 40))

def _rand(y0, y1, t=WALL):
    return prisma_y(UM, y0, y1).cut(prisma_y(UM, y0 - 1, y1 + 1, -t))
def turm_links():
    t = prisma_y(UM, Y_LW, Y_LI).union(_rand(Y_LI - 0.1, Y_SPLIT))
    t = t.union(box(-58.4, 58.4, Y_LI - 0.1, Y_RI - 0.3, Z_SHELF, Z_SHELF + SHELF_T))            # Boden
    t = t.union(cyl_y(0, ZS, 24.6, Y_LI - 0.1, Y_LW + 9.2))                                       # Lagerauge 6806
    for x, z in POSTS: t = t.union(cyl_y(x, z, 4.6, Y_LI - 0.1, Y_PO)).union(cone_y(x, z, 7.0, 4.6, Y_LI - 0.1, Y_LI + 8))
    t = t.intersect(prisma_y(UM, Y_LW - 1, Y_RI + 1))
    for T in (T_S2, T_S3): t = t.cut(servo_wandausschnitt(T, T_LW))
    t = t.cut(cyl_y(0, ZS, SEAT_6806/2, Y_LW - 1, Y_LW + 7.0)).cut(cyl_y(0, ZS, LIP06, -40, 0)).cut(sitzfase_y(0, ZS, SEAT_6806/2, Y_LW, +1))
    for x, z in POSTS: t = t.cut(einsatz_y(x, z, Y_PO, -1))
    for x in SHELF_X: t = t.cut(einsatz_y(x, Z_SHELF + SHELF_T/2, Y_RI - 0.3, -1))
    for x, y in DISC_SCREWS: t = t.cut(einsatz_z(x, y, Z_SHELF, +1, SHELF_T + 1))
    t = t.union(cyl_y(0, SV_Z - 4.8, 4.6, Y_LI - 0.1, Y_LW + 8.0))
    for x, z in GUARD_SCREWS: t = t.cut(einsatz_y(x, z, Y_LW, +1, 6.6 if x else 10.0))
    t = t.cut(cyl_z(0, 0, HORN_HOLE/2, 80, 100))                                                 # Zugang zu den Hornschrauben
    x, y, b, d = CAB
    return t.cut(box(x-b/2, x+b/2, y-d/2, y+d/2, Z_SHELF-1, Z_SHELF+SHELF_T+1).edges("|Z").fillet(4.0))

def kopf_rechts(t, x, z):
    """6804-Sitz in der rechten Wand, von aussen offen; Nut fuer die Kappe."""
    t = t.union(cyl_y(x, z, 24.2, Y_RW - 9.2, Y_RI + 0.1))
    t = t.cut(cyl_y(x, z, SEAT_6804/2, Y_RW - 7.0, Y_RW + 1)).cut(cyl_y(x, z, LIP04, 0, 40)).cut(sitzfase_y(x, z, SEAT_6804/2, Y_RW, -1))
    return t.cut(cyl_y(x, z, 21.4, Y_RW - 3.0, Y_RW + 1).cut(cyl_y(x, z, 18.9, 0, 40)))
def turm_rechts():
    t = prisma_y_fase(UM, Y_RI, Y_RW, 1.2).union(_rand(Y_SPLIT + 0.1, Y_RI + 0.1))
    t = kopf_rechts(t, 0, ZS)
    t = t.cut(box(-58.8, 58.8, -40, Y_RI, 80, Z_SHELF + SHELF_T + 0.2))
    for x, z in POSTS: t = tasche(t, x, z).intersect(prisma_y(UM, -60, 60))
    for x in SHELF_X: t = t.cut(cyl_y(x, Z_SHELF + SHELF_T/2, M3_CLEAR/2, 10, 40))
    return t

def _schutz(kontur, schrauben, y1=R_OUT, t=2.2):
    g = prisma_y(kontur, y1, Y_LW).cut(prisma_y(kontur, -100, 0, -t))
    for x, z in schrauben:
        g = g.union(cyl_y(x, z, 4.6, Y_LW - 4.0, Y_LW)); g = g.cut(cyl_y(x, z, M3_CLEAR/2, -60, 0))
    return g
def turm_schutz():
    g = _schutz(GUARD, GUARD_SCREWS)
    for x, z in GUARD_SCREWS[1:]:
        g = g.union(box(*sorted((x, x + math.copysign(9.0, x))), Y_LW - 4.0, Y_LW, z - 4.6, z + 4.6).intersect(prisma_y(GUARD, -50, -20)).cut(cyl_y(x, z, M3_CLEAR/2, -60, 0)))
    return g.union(box(-4, 4, Y_LW - 4.0, Y_LW, 92, SV_Z - 4.8).intersect(prisma_y(GUARD, -50, -20)).cut(cyl_y(0, SV_Z - 4.8, M3_CLEAR/2, -60, 0)))
Y_GS = Y_LW - 4.0                           # Kopfauflage der Schutzschrauben

# ================= T1-6 Armauflage: haelt den stromlosen Oberarm bei J2 = 6 Grad und deckt die Schulterritzel ab
J2_ANSCHLAG = 6.0
Y_AB0, Y_AB1 = -48.4, -45.8                # Platte vor den Ritzeln
def armauflage():
    r = 42.9                                # Rad (Kopfkreis r 42) laesst sich daran vorbei einschieben
    p = box(-SV_A - 18.8, SV_A + 18.8, Y_AB0, Y_AB1, Z_SHELF, 126.0).edges("|Y").fillet(3.0).union(box(-41.6, 41.6, Y_AB0, Y_AB1, Z_SHELF, 96)).cut(cyl_y(0, ZS, r, -60, -40))
    K = [(22.0, Y_AB0 + 0.1), (54.0, Y_AB0 + 0.1), (50.5, -52.5), (40.0, -61.0), (30.0, -66.5), (22.0, -66.5)]
    b = cq.Workplane("XY").workplane(offset=Z_SHELF).polyline(K).close().extrude(60).union(box(22.0, 54.0, Y_AB0, Y_AB1, Z_SHELF, Z_SHELF + 60))
    # Oberseite = Unterkante des Oberarms bei J2_ANSCHLAG (Tangente an r 29 und den Rohransatz)
    al = math.atan2(-15.0, 60.0) + math.asin((29.0 - 7.0)/math.hypot(60, 15)) + math.radians(J2_ANSCHLAG)
    f = lambda x: ZS + x*math.tan(al) - (R_ARM + 0.0)/math.cos(al)
    b = b.intersect(cq.Workplane("XZ").workplane(offset=40).polyline([(0, 80), (80, 80), (80, f(80)), (0, f(0))]).close().extrude(40)).cut(cyl_y(0, ZS, R_ARM + 0.6, -80, -40))
    F = [(-41.6, Y_AB0 + 0.1), (23.0, Y_AB0 + 0.1), (23.0, -66.5), (4.0, -66.5), (-24.0, -66.5), (-41.6, -56.0)]
    fuss = cq.Workplane("XY").workplane(offset=Z_SHELF).polyline(F).close().extrude(4.0)
    a = p.union(b).union(fuss)
    for x in (-40.35, -10.0): a = a.union(cq.Workplane("YZ").workplane(offset=x - 1.25).polyline([(Y_AB0 + 0.1, Z_SHELF + 3.9), (-60.0 if x > -20 else -55.0, Z_SHELF + 3.9), (Y_AB0 + 0.1, Z_SHELF + 18)]).close().extrude(2.5))
    a = a.cut(cyl_y(0, ZS, r, -80, -40))                # Rad und Oberarmkopf frei, auch im Klotz
    for x, y in AUFL_S: a = a.cut(cyl_z(x, y, M3_CLEAR/2, 80, 100)).cut(cyl_z(x, y, 3.6, Z_SHELF + 4.0, 100))
    return a
Z_AUFL = Z_SHELF + 4.0

def kappe():
    """Deckel ueber der Haltescheibe, klemmt in der Nut (Turm und Ellbogen). Rahmen: Achse = Y durch Ursprung."""
    k = cyl_y(0, 0, 23.0, Y_RW, Y_RW + 9.4).edges(">Y").fillet(3.0).cut(cyl_y(0, 0, 19.0, Y_RW - 1, Y_RW + 7.2))
    return k.union(cyl_y(0, 0, 21.28, Y_RW - 2.6, Y_RW + 0.1).cut(cyl_y(0, 0, 19.05, 0, 60)))

if __name__ == "__main__":
    for n, f in (("lagerturm", lagerturm), ("drehscheibe", drehscheibe), ("turm_links", turm_links), ("turm_rechts", turm_rechts), ("turm_schutz", turm_schutz), ("kappe", kappe)):
        s = f(); b = s.val().BoundingBox(); print(n, s.val().isValid(), len(s.solids().vals()), round(s.val().Volume()/1000, 1), "cm3", [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)])
