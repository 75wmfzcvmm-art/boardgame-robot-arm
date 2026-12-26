"""Hand V4 (Glied 3, Nickachse = Ursprung, X zur Greiferspitze, Y = Nickachse). Zwei Teile, beide ohne Stuetzen druckbar:
T4-2 Handwinkel (sitzt auf dem Horn von Servo 6) und T4-1 Handrumpf (Rollservo STS3032 und Lager 6804)."""
from arm import *
import sts3032 as S
from hand3 import R_BOT, R_PLATE, X_ROLL, RB_SEAT, RB_X0, RB_X1, RB_LIP, FL_X1, roll_trsf

Y_H6 = -HORN_FACE                           # Hornflaeche Servo 6
Y_ZO, Y_ZI = -28.0, -21.2                   # Zinke aussen / innen (Unterarmwand -19,9)
PRONG_SEAT = Y_H6 - 5.0                     # Kopfauflage M3x8, 3 mm im Horn
XQ0, XQ1 = 16.0, 21.5                       # Quersteg (Unterarmnase r 14,9)
YB0, YB1 = -10.4, 10.4                        # Rumpfbreite
ZB0, ZB1 = -15.4, 27.4                      # Rumpf unten / Dach
CAM_DZ = ZB1 - 24.0                         # Kamera sitzt entsprechend hoeher
Y_DACH = 12.5                               # Dachleiste breiter als der Rumpf (Einsaetze des Kamerahalters)
Q_SCREWS = [(-6.0, 21.9), (6.0, 21.9), (-5.4, -10.1)]    # (Y, Z), M3x8 von hinten
Q_CB = 3.0                                  # Kopf buendig
CAM_DX = 10.5                                # Kamerahalter 9 mm weiter vorn als in V3
CAM_INS = [(37.5 + CAM_DX, 8.5), (37.5 + CAM_DX, -8.5)]
R_RING = 19.0
X_FL = 47.5                                 # ab hier weitet sich der Rumpf zum Lagerring
EARS = [(hy, S.SHAFT_X - hx) for hx, hy in S.EAR_HOLES]          # (Y, Z)

def handwinkel():
    h = cyl_y(0, 0, 13.0, Y_ZO, Y_ZI).union(box(0, XQ1, Y_ZO, Y_ZI, -13.0, 13.0))
    h = h.union(prisma_y([(14.0, ZB1 - 4, 4.0), (14.0, ZB0 + 4, 4.0), (XQ1 - 0.1, ZB1 - 0.1, 0.1), (XQ1 - 0.1, ZB0 + 0.1, 0.1), (2.0, 9.0, 4.0), (2.0, -9.0, 4.0)], Y_ZO, Y_ZI))
    h = h.union(box(XQ0, XQ1, Y_ZO, Y_DACH, ZB0, ZB1))
    h = h.union(cyl_y(0, 0, HORN_D/2, Y_ZI - 0.1, Y_H6))
    for x, z in HORN_XY: h = h.cut(cyl_y(x, z, M3_CLEAR/2 - 0.1, -40, 0)).cut(cyl_y(x, z, 2.9, -40, PRONG_SEAT))
    h = h.cut(cyl_y(0, 0, 3.3, Y_H6 - 2.2, 0)).cut(cyl_y(0, 0, 1.6, -40, 0))
    for y, z in Q_SCREWS: h = h.cut(cyl_x(y, z, M3_CLEAR/2, 0, 40)).cut(cyl_x(y, z, 2.9, XQ0 - 4, XQ0 + Q_CB))
    return h

def handrumpf():
    K0 = rrect(YB0, YB1, ZB0, ZB1, 3.0)
    K1 = [(0.0, 0.0, R_RING), (-Y_DACH + 3, ZB1 - 3, 3.0), (Y_DACH - 3, ZB1 - 3, 3.0)]
    h = prisma_x(K0, XQ1, RB_X1 - 1).union(prisma_x(rrect(-Y_DACH, Y_DACH, 17.9, ZB1, 2.0), XQ1, RB_X1 - 0.5))
    # Aufweitung zum Ring: gestapelte Scheiben waeren haesslich, daher Kegel um die Rollachse, unten auf 45 Grad
    h = h.union(cone_x(0, 0, 10.0, R_RING, RB_X0 - 4.0 - (R_RING - 10.0), RB_X0 - 4.0)).union(cyl_x(0, 0, R_RING, RB_X0 - 4.1, RB_X1))
    h = h.union(prisma_x(K1, RB_X0 + 1.0, RB_X1))
    # Hohlraum fuer den Rollservo, nach +Y offen (Servo seitlich einschieben)
    m = 0.3; z0, z1 = S.SHAFT_X - S.BODY_L/2 - m, S.SHAFT_X + S.BODY_L/2 + m
    yb = S.BODY_W/2 + m; xt = R_BOT + S.BOSS_Z1 + 0.9
    h = h.cut(box(XQ1 - 1, xt, -yb, 30, z0, z1))
    # Decke des Hohlraums unter 45 Grad (Druck auf der Rueckseite stehend, sonst 280 mm2 ohne Auflage)
    xs = R_BOT + S.BODY_H + 0.7
    h = h.cut(prisma_poly_y([(xs - 0.1, z0 + 0.5), (xs - 0.1, z1), (xs, z1), (57.5, z1 - (57.5 - xs)), (57.5, z0 + 0.5)], -yb, YB1 + 0.1))
    # Laschen: Schlitz 1,4 + Luft vor den Auflagen, Auflage bei R_PLATE[1]
    ez0, ez1 = S.SHAFT_X - S.EAR_L/2 - 0.4, S.SHAFT_X + S.EAR_L/2 + 0.4
    h = h.cut(box(R_PLATE[1], R_PLATE[1] + 2.0, -yb, 30, ez0, ez1))
    # hinter den Auflagen bleibt Material (45-Grad-frei druckbar, Rumpf steht auf der Rueckseite)
    for y, z in EARS:
        h = h.cut(cyl_x(y, z, 0.9, R_PLATE[1] - 8.6, R_PLATE[1] + 0.1)).cut(cyl_x(y, z, 2.2, R_PLATE[1], RB_X1 + 1))
    # Horn und Lager
    h = h.cut(cyl_x(0, 0, 10.0, xt - 0.1, RB_X0)).cut(cyl_x(0, 0, 13.6, xt - 0.1, RB_X0 + 1)).cut(cyl_x(0, 0, RB_SEAT/2, RB_X0, RB_X1 + 1))
    # Stecker des Rollservos: unten, Kabel nach +Y
    h = h.cut(box(R_BOT + S.CABLE_Z[0] - 1.2, R_BOT + S.CABLE_Z[1] + 0.9, -3.8, 30, ZB0 + 2.4, z0 + 0.1))
    for y, z in Q_SCREWS: h = h.cut(cyl_x(y, z, INSERT_HOLE/2, XQ1 - 0.1, XQ1 + 6.6))
    for x, y in CAM_INS: h = h.cut(cyl_z(x, y, INSERT_HOLE/2, ZB1 - 6.2, ZB1 + 1))
    return h

if __name__ == "__main__":
    import kamera as K
    a, b = val(handwinkel()), val(handrumpf())
    s7 = place(S.solid(), roll_trsf()); ka = val(K.kamera_halter()).translate(cq.Vector(CAM_DX, 0, CAM_DZ))
    for n, s in (("winkel", a), ("rumpf", b)):
        bb = s.BoundingBox(); print(n, s.isValid(), len(s.Solids()), round(s.Volume()/1000, 1), [round(v, 1) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)])
    print("Servo7/Rumpf", round(b.intersect(s7).Volume(), 2), "Winkel/Rumpf", round(a.intersect(b).Volume(), 2), "Halter/Rumpf", round(ka.intersect(b).Volume(), 2), "Winkel/s7", round(a.intersect(s7).Volume(), 2))
    # Einschubweg Servo 7 aus +Y (ohne Horn)
    ohne = S.solid().cut(cq.Workplane("XY").workplane(offset=S.BOSS_Z1).rect(60, 60).extrude(20).val())
    for dy in (2, 8, 16, 30): print("Einschub", dy, round(b.intersect(place(ohne, roll_trsf()).translate(cq.Vector(0, dy, 0))).Volume(), 2))
    from bild import *
    bild([(a, W_), (b, W_), (s7, S_), (ka, O_)], "/tmp/h1.png", (0.8, 1, 0.6)); bild([(a, W_), (b, W_), (ka, O_)], "/tmp/h2.png", (-0.8, 0.5, 0.5)); bild([(a, W_), (b, W_)], "/tmp/h3.png", (1, -0.6, 0.4)); bild([(a, W_), (b, W_), (s7, S_)], "/tmp/h4.png", (0, 1, 0.01), schnitt=((0, 0, 0), (0, -1, 0)), para=True)
