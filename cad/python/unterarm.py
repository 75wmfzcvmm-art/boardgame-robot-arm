"""Unterarm: Ellbogengehaeuse T3-1/T3-2, Drehgehaeuse T3-3, Drehzapfen T3-4, Unterarm vorne T3-5, Deckel T3-6, Radschutz T3-7.
Rahmen L2: Ellbogenachse = Y-Achse, X entlang des Unterarms, Achse 4 = X-Achse."""
from arm import *
from turm import kopf_rechts, _schutz, tasche, Y_PO

HZ4 = 24.5                                  # halbe Hoehe Drehgehaeuse
UE = [(0.0, 0.0, R_HEAD), (-73.0, 9.9, 6.0), (-73.0, -9.9, 6.0), (X_SPLIT4 - 3.0, HZ4 - 3.0, 3.0), (X_SPLIT4 - 3.0, -HZ4 + 3.0, 3.0)]
T_S4 = servo_links(-CD_E, 0.0, +1)          # Ellbogenservo: Gehaeuse nach hinten
POST_E = [(-28.0, 18.0), (-28.0, -18.0)]     # Saeulen: rechts Verschraubung, links Radschutz
POST_V = (30.0, 15.0)                        # vorderer Einsatz fuer den Radschutz (nur links)
GUARD_E_S = POST_E + [POST_V]
END_E = (-81.0, 0.0)                         # hintere Schraube
UEH = UE + [(-81.0, 0.0, 7.4), (-28.0, 18.0, 8.4), (-28.0, -18.0, 8.4)]
def _rand(y0, y1, t=WALL):
    r = prisma_y(UEH, y0, y1).cut(prisma_y(UEH, y0 - 1, y1 + 1, -t))
    return r.cut(box(X_SPLIT4 - WALL - 0.1, X_SPLIT4 + 1, y0 - 1, y1 + 1, -HZ4 + WALL, HZ4 - WALL))          # vorne offen fuer das Drehgehaeuse

# ---- Zungen des Drehgehaeuses greifen oben und unten in das Ellbogengehaeuse
Z_TO = HZ4 - WALL - 0.15                     # Aussenflaeche Zunge 21,95
Z_TI = Z_TO - 7.4
X_TO = 15.0
ZUNGE_Y = (-23.9, 13.0)
SCR_L, SCR_R = (25.5, -19.5), (25.5, 4.0)    # (X, Y) der senkrechten Schrauben: linke / rechte Haelfte, je oben und unten

Z_S4 = 24.7                                  # ebene Kopfauflage dieser Schrauben
def ellbogen_links():
    e = prisma_y(UEH, Y_LW, Y_LI).union(_rand(Y_LI - 0.1, Y_SPLIT))
    e = e.union(cyl_y(0, 0, 24.6, Y_LI - 0.1, Y_LW + 9.2))
    for x, z in POST_E: e = e.union(cyl_y(x, z, 4.6, Y_LI - 0.1, Y_PO))
    e = e.union(cyl_y(*END_E, 4.6, Y_LI - 0.1, Y_PO)).union(cyl_y(*POST_V, 4.6, Y_LI - 0.1, -24.4)).union(box(POST_V[0] - 4.6, POST_V[0] + 4.6, Y_LI - 0.1, -24.4, POST_V[1], HZ4 - 1))
    e = e.intersect(prisma_y(UEH, -60, 60))
    e = e.cut(servo_wandausschnitt(T_S4, T_LW)).cut(box(35.6, 40, Y_LW - 1, Y_LI + 1, -10.0, 10.0))     # vorne Luft zu Servo 5
    e = e.cut(cyl_y(0, 0, SEAT_6806/2, Y_LW - 1, Y_LW + 7.0)).cut(cyl_y(0, 0, LIP06, -40, 0)).cut(sitzfase_y(0, 0, SEAT_6806/2, Y_LW, +1))
    for x, z in POST_E + [END_E]: e = e.cut(einsatz_y(x, z, Y_PO, -1))
    for x, z in GUARD_E_S: e = e.cut(einsatz_y(x, z, Y_LW, +1, 6.6 if (x, z) != POST_V else 9.0))
    for s in (1, -1):
        e = e.union(box(18.0, X_SPLIT4 - WALL, Y_LI - 0.1, Y_SPLIT, *sorted((s*(Z_TO + 0.15), s*23.8)))).cut(cyl_z(*SCR_L, M3_CLEAR/2, *sorted((s*15, s*40)))).cut(cyl_z(*SCR_L, M3_HEAD_D/2, *sorted((s*Z_S4, s*40))))
    return e

GUARD_E = [(0.0, 0.0, 32.4), (-CD_E, 0.0, 18.8), (-28.0, 18.0, 6.5), (-28.0, -18.0, 6.5), (30.0, 15.0, 6.5)]
def ellbogen_rechts():
    e = prisma_y_fase(UEH, Y_RI, Y_RW, 1.2).union(_rand(Y_SPLIT + 0.1, Y_RI + 0.1))
    e = kopf_rechts(e, 0, 0)
    for x, z in POST_E + [END_E]:
        e = e.cut(cyl_y(x, z, 4.9, -30, Y_RI))                                                # Platz fuer die Saeulen der linken Haelfte
        e = tasche(e, x, z)
    e = e.intersect(prisma_y(UEH, -60, 60))
    for s in (1, -1):
        e = e.union(box(18.0, X_SPLIT4 - WALL, Y_SPLIT + 0.1, 14.0, *sorted((s*(Z_TO + 0.15), s*23.8)))).cut(cyl_z(*SCR_R, M3_CLEAR/2, *sorted((s*15, s*40)))).cut(cyl_z(*SCR_R, M3_HEAD_D/2, *sorted((s*Z_S4, s*40))))
    return e

# ================= T3-3 Drehgehaeuse mit Servo 5 (Achse 4)
T_S5 = T_rows([(0, 0, 1, X4 - PAD_T), (1, 0, 0, -SERVO_SHAFT_OFF), (0, 1, 0, 0)])       # Servo-z -> +X, Gehaeuse nach -Y
YB = (-38.1, 24.0)                            # Breite
KB = rrect(YB[0], YB[1], -HZ4, HZ4, 7.0)
KABEL4 = (59.0, 0.0)                          # Kabelaustritt in der rechten Wand (X, Z)
def drehgehaeuse():
    d = prisma_x(KB, X_SPLIT4, X4_B1).cut(prisma_x(KB, X_SPLIT4 - 1, X4_B1 + 1, -WALL))
    d = d.union(prisma_x(KB, X4, X4 + X4_WALL, -0.5)).union(cyl_x(0, 0, 24.0, X4 + 0.1, X4_B1))
    # Zungen oben und unten, unten im Gehaeuse mit 45-Grad-Anlauf
    for s in (1, -1):
        za, zb = sorted((s*Z_TI, s*Z_TO))
        z = box(X_TO, X_SPLIT4 + 6, *ZUNGE_Y, *sorted((s*(Z_TO - 4.0), s*Z_TO)))
        for (x, y) in (SCR_L, SCR_R): z = z.union(box(x - 5, X_SPLIT4 + 1, max(y - 5, ZUNGE_Y[0]), y + 5, za, zb))
        d = d.union(z)
        k = cq.Workplane(obj=cq.Workplane("XZ").workplane(offset=-ZUNGE_Y[1]).polyline([(X_SPLIT4 + 0.0, s*Z_TI), (X_SPLIT4 + 0.0, s*(HZ4 - 0.5)), (X_SPLIT4 + 12.5, s*(HZ4 - 0.5)), (X_SPLIT4 + 3.0, s*Z_TI)]).close().extrude(ZUNGE_Y[1] - ZUNGE_Y[0]).val())
        d = d.union(k)
        for (x, y) in (SCR_L, SCR_R): d = d.cut(einsatz_z(x, y, s*Z_TO, -s, 8.0))
    d = d.cut(box(24.6, 35.4, -40, -24.0, 9.6, 30)).cut(cyl_y(0, 0, 25.3, -40, -21.8))                                                 # Freiraum Lagerauge
    for x, y, z in schraublage(T_S5, SERVO_MOUNT, 0):
        if abs(y) > 15: d = d.union(cyl_x(y, z, 4.6, X4 + 0.1, X4_B1))          # Saeulen um die zwei aeusseren Servoschrauben, sonst beginnt ihr Loch beim Druck in der Luft
    d = d.cut(servo_wandausschnitt(T_S5, X4_WALL))
    d = d.cut(cone_x(0, 0, 12.6, LIP06, X4 + 3.6, X4_B0 - 0.8)).cut(cyl_x(0, 0, LIP06, X4_B0 - 0.81, X4_B1 + 1)).cut(cyl_x(0, 0, SEAT_6806/2, X4_B0, X4_B1 + 1)).cut(cone_x(0, 0, SEAT_6806/2, SEAT_6806/2 + FASE_SITZ + 0.01, X4_B1 - FASE_SITZ, X4_B1 + 0.01))
    for x, y, z in schraublage(T_S5, SERVO_MOUNT, 0): d = d.cut(cyl_x(y, z, M2_HEAD_D/2, X4 + 2.4, X4_B0 + 2 if abs(y) < 15 else X4_B1 + 1))
    k = cq.Workplane("XZ").workplane(offset=-40).center(*KABEL4).slot2D(15.0, 9.0, 90).extrude(20)
    return d.cut(k)

# ================= T3-4 Drehzapfen
X_ZE = 101.0                                   # vorderes Ende
X_ZS = X4_HORN + 5.0                          # Kopfauflage M3x8
R_SP = 17.8
ANG_R = (45, 135, 225, 315)                   # 4 radiale Schrauben
X_RAD = 94.7
X_V0 = X4_B1 + 1.2                            # Anfang Unterarm vorne
def drehzapfen():
    z = cyl_x(0, 0, HORN_D/2, X4_HORN, X4_HORN + 1.6).union(cone_x(0, 0, HORN_D/2, J30/2 - 0.3, X4_HORN + 1.5, X4_B0 - 0.4)).union(cyl_x(0, 0, J30/2, X4_B0 - 0.5, X4_B1 + 0.3)).union(cyl_x(0, 0, R_BUND, X4_B1 + 0.15, X_V0 + 0.1)).union(cyl_x(0, 0, R_SP, X_V0, X_ZE))
    z = z.cut(cq.Workplane(obj=schaecht_z(10.5, X_ZS, X_ZE + 1).val().rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 90))).cut(cyl_x(0, 0, 3.3, 60, X4_HORN + 2.2))
    for a, b in HORN_XY: z = z.cut(cyl_x(a, b, M3_CLEAR/2 - 0.1, 60, X_ZS - MEMBRAN))
    for a in ANG_R:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        z = z.cut(_cylr(a, INSERT_HOLE/2, 9.0, 19.0))
    return z
def _cylr(a, r, r0, r1, x=X_RAD):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return cq.Workplane(obj=cq.Solid.makeCylinder(r, r1 - r0, cq.Vector(x, r0*c, r0*s), cq.Vector(0, c, s)))
R_RS = 20.4                                   # Kopfauflage der radialen Schrauben

# ================= T3-5 Unterarm vorne mit Servo 6 (Nicken)
T_S6 = T_rows([(1, 0, 0, L2 - SERVO_SHAFT_OFF), (0, 0, -1, 0), (0, 1, 0, 0)])             # Horn nach -Y
YV0, YV1 = -PAD_T - 4.0, 17.6                 # linke Wand aussen / offene Seite
ZV = 14.9
R_HUL = 22.8
X_FEN = 122.0                                 # ab hier rechts offen
DECK_X = (136.0, 224.0)
DECK_S = [(141.0, 8.2), (216.0, -8.2)]       # Deckelschrauben (X, Z)
def _kreis4(r): return [(r*0.35*sy, r*0.35*sz, r*0.505) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
KV = rrect(YV0, YV1, -ZV, ZV, 3.0)
KR = [(sy*10.0, sz*10.0, R_HUL - 0.7 - 14.142) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]    # fast runder Umriss mit 4 Boegen
def unterarm_vorne():
    xa, xb, xe = 109.0, 133.0, L2 + ZV
    v = cyl_x(0, 0, R_HUL, X_V0, xa).union(loft_x(KR, xa - 1.0, KV, xb)).union(prisma_x(KV, xb, xe))
    # innen
    i = cyl_x(0, 0, R_SP + 0.15, X_V0 - 1, X_ZE + 0.3).union(cone_x(0, 0, R_SP + 0.1, 14.6, X_ZE + 0.2, X_ZE + 5.0))
    KVi = rrect(YV0 + 4.0, YV1 - WALL, -ZV + 2.2, ZV - 2.2, 0.6); KRi = [(sy*9.0, sz*9.0, 15.5 - 12.728) for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    i = i.union(loft_x(KRi, X_ZE + 3.0, KVi, xb)).union(prisma_x(KVi, xb, L2 + 40))
    i = i.union(box(X_FEN, L2 + 40, YV1 - WALL - 5, 60, -ZV + 2.2, ZV - 2.2))                   # rechte Seite offen
    v = v.cut(i).cut(box(xb + 2, 214.0, YV0 + WALL, YV0 + 5, -ZV + 2.2, ZV - 2.2)).cut(cq.Workplane("XY").workplane(offset=-ZV + 2.2).polyline([(213.9, YV0 + WALL), (213.9, YV0 + 4.05), (216.0, YV0 + 4.05)]).close().extrude(2*(ZV - 2.2)))
    v = v.intersect(prisma_y([(0, 0, 40), (L2, 0, ZV)], -60, 60).union(box(80, L2, -60, 60, -40, 40)))   # Nase rund um die Nickachse
    v = v.cut(box(X_FEN - 8, xe + 1, YV1, 60, -40, 40)).cut(box(L2 + 1.0, xe + 1, YV0 + 4.0, 60, -40, 40))   # vorn schaut der Servo heraus
    for x, z in DECK_S:                                                                        # Dome fuer den Deckel
        s = math.copysign(1, z); y0 = YV1 - 9.0
        b = box(x - 4.6, x + 4.6, y0, YV1, *sorted((z - s*4.4, s*(ZV - 0.5))))
        r = cq.Workplane("XZ").workplane(offset=-YV1).polyline([(x - 4.55, z - s*4.4), (x - 4.55, s*(ZV - 1)), (x - 4.6 - 9.0, s*(ZV - 1))]).close().extrude(YV1 - y0)
        v = v.union(b).union(r).cut(einsatz_y(x, z, YV1, -1))
    v = v.cut(servo_wandausschnitt(T_S6, 4.0))
    for a in ANG_R:
        v = v.cut(_cylr(a, M3_CLEAR/2, 10, 30)).cut(_cylr(a, 3.1, R_RS, 30))
    return v

def deckel():
    d = prisma_y_fase(rrect(DECK_X[0], DECK_X[1], -ZV, ZV, 3.0), YV1, YV1 + 2.6, 0.8)
    for s in (1, -1): d = d.union(box(DECK_X[0] + 16, DECK_X[1] - 24, YV1 - 2.0, YV1 + 0.1, *sorted((s*(ZV - 2.35), s*(ZV - 4.75)))))
    for x, z in DECK_S: d = d.cut(cyl_y(x, z, M3_CLEAR/2, 0, 40))
    return d

def ellbogen_schutz():
    g = _schutz(GUARD_E, GUARD_E_S)
    for x, z in GUARD_E_S:
        n = math.hypot(x, z); q = (x + 8*x/n, z + 8*z/n)
        g = g.union(prisma_y([(x, z, 4.6), (q[0], q[1], 4.6)], Y_LW - 4.0, Y_LW).intersect(prisma_y(GUARD_E, -60, -20)).cut(cyl_y(x, z, M3_CLEAR/2, -60, 0)))
    return g

if __name__ == "__main__":
    for n, f in (("ellbogen_links", ellbogen_links), ("ellbogen_rechts", ellbogen_rechts), ("drehgehaeuse", drehgehaeuse), ("drehzapfen", drehzapfen), ("unterarm_vorne", unterarm_vorne), ("deckel", deckel), ("ellbogen_schutz", ellbogen_schutz)):
        s = f(); b = s.val().BoundingBox(); print(n, s.val().isValid(), len(s.solids().vals()), round(s.val().Volume()/1000, 1), "cm3", [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)], flush=True)
