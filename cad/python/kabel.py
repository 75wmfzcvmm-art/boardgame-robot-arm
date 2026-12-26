"""Kabelwege V4 als Stuetzpunkte in Gliedrahmen, Laengen ueber viele Posen, Freigang."""
import math, sys
from arm import *
import gesamt as G, basis as BA, turm as TU, unterarm as UA, hand3 as H3, hand4 as H4, greifer2 as G2, sts3032 as S, netz as N, raeder as RD
R_BUS, R_KLEIN = 2.3, 1.3
P = lambda T, y: pt(T, (PLUG_X, y, PLUG_END))                        # Steckerende (Servo-y = +-5,2)
P2 = lambda T, y: pt(T, (PLUG_X, y, PLUG_END - 2.5))
def zapfen_eintritt(fenster_deg, r, y): a = math.radians(fenster_deg); return (r*math.cos(a), y, r*math.sin(a))
def kabel(pose):
    T1 = mul(T_tr(0, 0, OLD_Z), BA.servo_trsf()); K = {}
    K["K1"] = [("W", (-28, 0, 20)), ("W", (-20, -6, 14)), ("W", (-15, -12, 6.3)), ("W", (-5.2, -14.05, 6.3)), ("W", P(T1, 5.2))]
    # Schlaufe in der Kabelkammer: Punkte auf r 34 zwischen festem Fenster (156 Grad) und mitdrehendem Fenster (156 Grad + J1)
    a0, a1 = 156.0, 156.0 + math.degrees(pose[0]); n = max(2, int(abs(a1 - a0)/12)); kam = [("W", (34*math.cos(math.radians(a0 + (a1-a0)*i/n)), 34*math.sin(math.radians(a0 + (a1-a0)*i/n)), 70 + 6*i/n)) for i in range(n+1)]
    K["K2"] = [("W", P(T1, -5.2)), ("W", (5.2, -13.5, 6.3)), ("W", (-5, -3, 6.3)), ("W", (-17.5, 6, 11)), ("W", (-18.5, 11, 32)), ("W", (-26.5, 12, 45)), ("W", (-26.5, 12, 62))] + kam + [("B", (-28, 12.6, 84)), ("B", (-28, 12.6, 99)), ("B", (-34, 17, 101)), ("B", P2(TU.T_S3, -5.2)), ("B", P(TU.T_S3, -5.2))]
    K["K3"] = [("B", P(TU.T_S3, 5.2)), ("B", P2(TU.T_S3, 5.2)), ("B", (-20, 16, 121)), ("B", (20, 16, 121)), ("B", P2(TU.T_S2, -5.2)), ("B", P(TU.T_S2, -5.2))]
    ws = zapfen_eintritt(G.WF_S, 20, -6); we = zapfen_eintritt(G.WF_E, 20, -6)
    K["K4"] = [("B", P(TU.T_S2, 5.2)), ("B", P2(TU.T_S2, 5.2)), ("B", (24, 14, 100)), ("B", (6, 6, 122)), ("L1", ws), ("L1", (0, -8, 0)), ("L1", (0, -50, 0)), ("L1", (12, -61, 0)), ("L1", (L1/2, -61, 0)), ("L1", (L1 - 12, -61, 0)), ("L1", (L1, -50, 0)), ("L1", (L1, -8, 0)),
               ("L1", (L1 + we[0], we[1], we[2])), ("L2", (-23, 9, 0)), ("L2", (-35, 13.5, -4)), ("L2", P2(UA.T_S4, -5.2)), ("L2", P(UA.T_S4, -5.2))]
    K["K5"] = [("L2", P(UA.T_S4, 5.2)), ("L2", P2(UA.T_S4, 5.2)), ("L2", (-35, 13, 6.5)), ("L2", (-22, 10, 9)), ("L2", (-9, 8, 19)), ("L2", (8, 4, 18)), ("L2", (16, 0, 11)), ("L2", (19, -8, 8)), ("L2", P2(UA.T_S5, 5.2)), ("L2", P(UA.T_S5, 5.2))]
    a4 = math.degrees(pose[3]); n = max(2, int(abs(a4)/15)); bogen = [("L2", (64, 28.5, 0)), ("L2", (88, 30, 0))] + [("L2", (92 + 14*i/n, 30*math.cos(math.radians(a4*i/n)), 30*math.sin(math.radians(a4*i/n)))) for i in range(n+1)]
    K["K6"] = [("L2", P(UA.T_S5, -5.2)), ("L2", P2(UA.T_S5, -5.2)), ("L2", (24, 0, -9)), ("L2", (34, 14.5, -5)), ("L2", (50, 16.5, 0)), ("L2", (57, 22, 0))] + bogen + [("L2b", (118, 24, 0)), ("L2b", (130, 13, 0)), ("L2b", (205, 12, 1)), ("L2b", (222, 14, 5)), ("L2b", (229, 21, 5.2)), ("L2b", (240, 28, 5.2)), ("L2b", P2(UA.T_S6, 5.2)), ("L2b", P(UA.T_S6, 5.2))]
    K["K7"] = [("L2b", P(UA.T_S6, -5.2)), ("L2b", P2(UA.T_S6, -5.2)), ("L2b", (240, 27, -5.2)), ("L2b", (229, 21, -4)), ("L2b", (221, 12, -1)), ("L2b", (200, 6, 1.5)), ("L2b", (186, 2, -1.5)), ("L2b", (184, 0, -5))]
    # Hand: feste Servokabel (duenn), am Nickgelenk rechts nahe der Achse vorbei
    hin = [("L3", (4, 27, 2)), ("L2b", (262, 27, 10)), ("L2b", (246, 25, 12)), ("L2b", (230, 20, 9)), ("L2b", (222, 10, 6)), ("L2b", (214, 2, 0.5))]
    xr = R7 = H3.R_BOT + sum(S.CABLE_Z)/2; zr = S.SHAFT_X - S.BODY_L/2 - S.PLUG_L
    K["S7"] = [("L3", (xr, 0, zr + 0.5)), ("L3", (xr, 3, zr - 0.6)), ("L3", (xr, 16, zr - 0.6)), ("L3", (20, 24, -6))] + hin
    xg = G2.GS_BOT + sum(S.CABLE_Z)/2; yg = -S.SHAFT_X + S.BODY_L/2 + S.PLUG_L; F = G.frames(*pose)
    q = gp_Pnt(16, 27, 0).Transformed(F["L4"]).Transformed(F["L3"].Inverted()); w0 = math.degrees(math.atan2(q.Z(), q.Y())); w1 = 5.0; m = max(1, int(abs(w1 - w0)/15))
    K["S8"] = [("L4", (xg, yg - 0.5, 0)), ("L4", (xg, yg + 4, 0)), ("L4", (22, 27, 0)), ("L4", (16, 27, 0))] + [("L3", (q.X(), 27*math.cos(math.radians(w0 + (w1-w0)*i/m)), 27*math.sin(math.radians(w0 + (w1-w0)*i/m)))) for i in range(m+1)] + [("L3", (50, 27, 3)), ("L3", (36, 24, 4))] + hin
    c = lambda x, y, z: ("L3", (x + H4.CAM_DX, y, z + H4.CAM_DZ))
    K["U"] = [c(37, 0, 38), c(30, 0, 36), c(20, 6, 31), c(10, 18, 27), ("L3", (12, 27, 12))] + hin[:4] + [("L2b", (222, 13, 8)), ("L2b", (205, 13, 3)), ("L2b", (130, 14, -4)), ("L2b", (118, 25, -4))] + [(f, (p[0], p[1]*1.0, p[2])) for f, p in reversed(bogen)] + [("L2", (57, 22, 0)), ("L2", (50, 16.5, 3)), ("L2", (30, 12, 0)), ("L2", (22, 2, -13)), ("L2", (6, -2, -20)), ("L2", (-12, 1, -18)), ("L2", (-21, 3, -7))] + [("L1", (L1 + we[0], we[1], we[2])), ("L1", (L1, -8, 0)), ("L1", (L1, -50, 0)), ("L1", (L1 - 12, -63, 4)), ("L1", (12, -63, 4)), ("L1", (0, -50, 0)), ("L1", (0, -8, 0)), ("L1", ws), ("B", (-10, 4, 124)), ("B", (-26, 14, 108)), ("B", (-26, 12, 99)), ("B", (-26, 12, 84))] + list(reversed(kam)) + [("W", (-26.5, 12, 62)), ("W", (-26.5, 12, 45)), ("W", (-38, -10, 34)), ("W", (-48, -30, 28)), ("W", (-62, -28, 15)), ("W", (80*math.cos(math.radians(195)), 80*math.sin(math.radians(195)), 14))]
    return K
NAMEN = {"K1": "K1 Treiber zu Servo 1", "K2": "K2 Servo 1 zu Servo 3", "K3": "K3 Servo 3 zu Servo 2", "K4": "K4 Servo 2 zu Servo 4", "K5": "K5 Servo 4 zu Servo 5", "K6": "K6 Servo 5 zu Servo 6", "K7": "K7 Servo 6 zum Wandler", "S7": "Kabel von Servo 7 (Rollen)", "S8": "Kabel von Servo 8 (Greifer)", "U": "USB-Kabel der Kamera"}
def punkte(pose, pts): F = G.frames(*pose); return [pt(F[f], p) for f, p in pts]
def laenge(Q): return sum(math.dist(a, b) for a, b in zip(Q[:-1], Q[1:]))
def rohr(Q, r):
    t = []
    for a, b in zip(Q[:-1], Q[1:]):
        d = cq.Vector(*b) - cq.Vector(*a)
        if d.Length > 1e-6: t += [cq.Solid.makeCylinder(r, d.Length, cq.Vector(*a), d.normalized()), cq.Solid.makeSphere(r, cq.Vector(*b), angleDegrees1=-90, angleDegrees2=90)]
    return cq.Compound.makeCompound(t)
RAD = lambda k: R_KLEIN if k[0] == "S" else (2.0 if k == "U" else R_BUS)
if __name__ == "__main__":
    import manifold3d as m3, numpy as np
    from pruef_pose import posen
    PP = posen(); L = {}
    for n, p in PP:
        for k, pts in kabel(p).items(): L.setdefault(k, []).append(laenge(punkte(p, pts)))
    for k, v in L.items(): print(f"{NAMEN[k]:32s} {min(v):5.0f} .. {max(v):5.0f} mm")
    def roehre(Q, r):
        ps = []
        for a, b in zip(Q[:-1], Q[1:]):
            s = m3.Manifold.sphere(r, 12); ps.append(m3.Manifold.batch_hull([s.translate(a), s.translate(b)]))
        return ps
    IGN = {"K1": {"servo1", "treiber"}, "K2": {"servo1", "servo3"}, "K3": {"servo3", "servo2"}, "K4": {"servo2", "servo4"}, "K5": {"servo4", "servo5"}, "K6": {"servo5", "servo6"}, "K7": {"servo6", "wandler", "verteiler"}, "S7": {"servo7", "verteiler"}, "S8": {"servo8", "verteiler"}, "U": {"kamera"}}
    test = [q for q in PP if q[0] in sys.argv[1:]] or [q for q in PP if q[0] in ("e4/trag", "a1/greif", "e1/greif", "h8/greif", "h8/trag", "e2/greif", "a8/trag", "d5/greif", "J4=90", "J4=-90", "J5=91", "J6=90", "J6=-90", "ablage60,300,30")]
    for n, p in test:
        A = N.items(p); print("--", n)
        for k, pts in kabel(p).items():
            Q = punkte(p, pts); hits = {}
            for i, t in enumerate(roehre(Q, RAD(k)*0.9)):
                bb = t.bounding_box()
                for m, (g, s) in A.items():
                    if m in IGN[k]: continue
                    b = s.bounding_box()
                    if any(bb[q+3] < b[q] or b[q+3] < bb[q] for q in range(3)): continue
                    v = (t ^ s).volume()
                    if v > 2: hits.setdefault(m, []).append((i, round(v)))
            if hits: print("  ", k, hits)
