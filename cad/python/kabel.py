"""V3.5 Kabelplan: Servobus als 3-adriges Kabel (Masse, Versorgung, Daten), Servo zu Servo gesteckt.
12 V von der Basis bis zum Unterarm-Drehservo (Servo 6), dann ueber Achse 4 in den vorderen Unterarm.
Dort sitzen Spannungswandler 12->6 V (Pololu D36V50F6) und ein Verteiler fuer die drei STS3032 (feste 20-cm-Kabel).

Jedes Kabel ist eine Folge von Stuetzpunkten in einem Gliedrahmen:
  W   Basis/Welt, fest          B   Drehteller (Grundplatte, Schulterbock)
  L1  Oberarm (Schulterachse)   L2  Unterarm hinten (Ellbogenachse)
  L2b Unterarm vorne (Achse 4)  L3  Hand (Nickachse)   L4  Greifer (Rollachse)
Zwischen zwei Rahmen haengt das Kabel als Schlaufe; die Laenge haengt von der Pose ab (max. ueber viele Posen)."""
import math, cadquery as cq
from OCP.gp import gp_Pnt
from params import *
import gesamt as G, ellbogen as eb, basis as BA, hand3 as h3, greifer2 as g2, sts3032 as S

R_CABLE = 2.3                       # 3 Adern Silikonlitze 22/22/26 AWG verdrillt, ca. 4,5 mm
L1X = L1                            # Ellbogenachse im Oberarmrahmen
pA, pB = eb.PLUG_A_X, eb.PLUG_B_X
Z6 = SERVO_SHAFT_OFF + 1.6          # Steckerhoehe Servo 6 im Unterarm
X6 = eb._d4 - 16.1 - 8.0            # Stecker-Ende Servo 6 (Stecker zeigen zum Ellbogen)

def frames(pose):
    B, L1T, L2T, L2bT, L3T, L4T = G.frames(*pose)
    from OCP.gp import gp_Trsf
    return {"W": gp_Trsf(), "B": B, "L1": L1T, "L2": L2T, "L2b": L2bT, "L3": L3T, "L4": L4T}

def _arc(cx, cz, r, a0, a1, n=8, y=0.0, frame="L1"):
    return [(frame, (cx + r*math.cos(math.radians(a0 + (a1 - a0)*i/n)), y, cz + r*math.sin(math.radians(a0 + (a1 - a0)*i/n))))
            for i in range(n + 1)]

def schulter_schlaufe(pose):
    """Schlaufe von der rechten Wange (B) zum Kabeleinlass der Oberarm-Nabe (L1): Bogen r 31 um die Schulterachse,
    hinter/ueber der Trommel (r 22), Y 21."""
    a1 = math.degrees(pose[1])
    a_end = a1 + math.degrees(math.atan2(0, 34))
    a0 = 230.0
    pts = []
    n = 10
    for i in range(1, n):
        a = a0 + (a_end - a0)*i/n
        pts.append(("B", (SHOULDER[0] + 31*math.cos(math.radians(a)), 21.0, SHOULDER[1] + 31*math.sin(math.radians(a)))))
    return pts

def ellbogen_wickel(pose):
    """Kabel legt sich ueber den runden Kopf (r 27 um die Ellbogenachse) und laeuft dann zum Haubenloch des Unterarms."""
    a2 = pose[2]
    th = -a2
    # Haubenloch-Punkt F im L1-Rahmen (Ursprung Ellbogenachse)
    fx, fz = 84.0, 19.0
    Fx = fx*math.cos(th) + fz*math.sin(th); Fz = -fx*math.sin(th) + fz*math.cos(th)
    r = 27.0
    d = math.hypot(Fx, Fz); phF = math.degrees(math.atan2(Fz, Fx))
    pht = phF + math.degrees(math.acos(min(1.0, r/d)))
    a0 = 100.0
    pts = []
    if pht < a0:
        n = max(2, int((a0 - pht)/15))
        pts += [("L1", (L1X + r*math.cos(math.radians(a0 + (pht - a0)*i/n)), 0.0, r*math.sin(math.radians(a0 + (pht - a0)*i/n))))
                for i in range(n + 1)]
    return pts

def achse4_schlaufe(pose):
    """Schlaufe um die Unterarm-Drehachse: Bogen r 35 um die X-Achse, vom Haubenaustritt (22 Grad) bis zum Fenster."""
    a4 = math.degrees(pose[3])
    p0, p1 = 22.0, a4 + 20.0
    n = max(3, int(abs(p1 - p0)/12))
    return [("L2", (168 + 18*i/n, 38*math.cos(math.radians(p0 + (p1 - p0)*i/n)), 38*math.sin(math.radians(p0 + (p1 - p0)*i/n))))
            for i in range(n + 1)]

def roll_schlaufe(pose, p4=(12.0, 25.0, 0.0), p3=(60.0, 22.0, 14.0), r=26.5):
    """V3.8b: Greiferkabel legt sich als Bogen r 26,5 um die Rollachse (ausserhalb Lagerring r 18,5)."""
    F = frames(pose)
    q = gp_Pnt(*p4).Transformed(F["L4"]).Transformed(F["L3"].Inverted())
    a0 = math.degrees(math.atan2(q.Z(), q.Y())); a1 = math.degrees(math.atan2(p3[2], p3[1]))
    while a1 - a0 > 180: a0 += 360
    while a0 - a1 > 180: a0 -= 360
    n = max(1, int(abs(a1 - a0)/15))
    return [("L3", (q.X() - (q.X() - p3[0])*i/(n + 1), r*math.cos(math.radians(a0 + (a1 - a0)*i/n)), r*math.sin(math.radians(a0 + (a1 - a0)*i/n))))
            for i in range(n + 1)]

def kabel(pose):
    """Gibt {Name: [(Rahmen, (x,y,z)), ...]} zurueck."""
    sv = BA.servo_trsf()
    z1 = Z_SHELL_BOT_PLUG = -27.9 - 16.1 - 8.0      # Stecker-Ende unter Servo 1
    K = {}
    K["K1 Treiber - Basisservo"] = [("W", (-28, 0, -40)), ("W", (-20, -6, -44)), ("W", (-15, -10, -54)), ("W", (-5.2, -14.1, -54)), ("W", (-5.2, -14.1, z1))]
    K["K2 Basis - Schulter vorne"] = [("W", (5.2, -14.1, z1)), ("W", (5.2, -14.1, -54)), ("W", (14, -5, -54)), ("W", (19, 19, -46)),
        ("W", (19, 19, -14)), ("W", (19, 19, -6)), ("B", (8, 26.2, -3)), ("B", (8, 26.2, 10)), ("B", (20, 26.3, 14)), ("B", (28, 27, 15)),
        ("B", (33.1, 33.5, 19.2)), ("B", (33.1, 31.5, 19.2))]
    K["K3 Schulter vorne - hinten"] = [("B", (33.1, 31.5, 29.6)), ("B", (33.1, 35, 30.5)), ("B", (-31.9, 35, 30.5)), ("B", (-31.9, 31.5, 29.6))]
    K["K4 Schulter - Ellbogen B"] = ([("B", (-31.9, 31.5, 19.2)), ("B", (-31.9, 35, 22)), ("B", (-26, 35, 30.5)), ("B", (-12, 35, 33)), ("B", (-8, 35, 45)),
        ("B", (-7, 35, 55.5)), ("B", (-5, 26, 56.5))] + schulter_schlaufe(pose) +
        [("L1", (34, 18, 0)), ("L1", (34, 9, 0)), ("L1", (46, 0, 0)), ("L1", (139, 0, 0)), ("L1", (L1X - 165, 0, 0)),
         ("L1", (L1X - 152, 0, 0)), ("L1", (L1X - 149, 0, 18)), ("L1", (L1X - 128, 0, 18)), ("L1", (L1X + pB, -10, 18)),
         ("L1", (L1X + pB, -22, 14)), ("L1", (L1X + pB, -27.5, 9)), ("L1", (L1X + pB, -27.5, 5.2)), ("L1", (L1X + pB, -25, 5.2))])
    K["K5 Ellbogen B - A"] = [("L1", (L1X + pB, -25, -5.2)), ("L1", (L1X + pB, -28, -3)), ("L1", (L1X + pB, -28, 4)),
        ("L1", (L1X + pB, -26, 13)), ("L1", (L1X + pB, -12, 18)), ("L1", (L1X + pB + 3, 0, 18)), ("L1", (L1X - 45, 0, 18)), ("L1", (L1X - 34, 4, 18)),
        ("L1", (L1X - 33, 13, 11)), ("L1", (L1X - 33, 22, 9.5)), ("L1", (L1X - 40, 26.5, 8.5)), ("L1", (L1X + pA + 3, 27, 6.5)),
        ("L1", (L1X + pA, 27, 5.2)), ("L1", (L1X + pA, 25, 5.2))]
    K["K6 Ellbogen A - Unterarm-Drehservo"] = ([("L1", (L1X + pA, 25, -5.2)), ("L1", (L1X + pA, 27.5, -5.2)), ("L1", (L1X + pA + 4, 28, 3)),
        ("L1", (L1X - 42, 27, 10)), ("L1", (L1X - 28.5, 22, 9.5)), ("L1", (L1X - 28.5, 12, 12)), ("L1", (L1X - 28, 4, 17)),
        ("L1", (L1X - 27, 0, 21.5)), ("L1", (L1X - 20, 0, 26)), ("L1", (L1X - 6, 0, 27))] + ellbogen_wickel(pose) +
        [("L2", (80, 0, 19)), ("L2", (88, 0, 17.5)), ("L2", (96, -2, 17)), ("L2", (X6 - 2, -5.2, Z6)), ("L2", (X6, -5.2, Z6))])
    K["K7 Unterarm-Drehservo - Wandler"] = [("L2", (X6, 5.2, Z6)), ("L2", (X6 - 2.5, 8, Z6)), ("L2", (99, 21, 15)), ("L2", (110, 22, 20)),
        ("L2", (145, 22, 20)), ("L2", (154, 22.5, 17)), ("L2", (158, 31, 16)), ("L2", (162, 34, 14))] + achse4_schlaufe(pose) + [
        ("L2b", (200, 27, 2)), ("L2b", (207, 14, 5)), ("L2b", (207, 6, 5))]
    # STS3032: feste Kabel 200 mm vom Servo zum Verteiler (L2b X 223)
    # V3.8b: Kabel an der Wellenseite (STEP-Modell), Stecker-Ende = S.kabel_austritt()
    P_X = eb.P_X; cy = eb.P_Y0 - sum(S.CABLE_Z)/2; xe = P_X - S.SHAFT_X + S.BODY_L/2 + S.PLUG_L; zc = -S.BODY_W/2 - 2.6
    K["S5 Nickservo (Servokabel)"] = [("L2b", (xe - 0.5, cy, 0)), ("L2b", (xe + 1.0, cy, -2.5)), ("L2b", (xe - 1.2, cy, zc + 1.0)),
        ("L2b", (P_X + 3, cy, zc)), ("L2b", (P_X - 19.5, cy, zc)), ("L2b", (P_X - 23, 4.5, -6.0)), ("L2b", (P_X - 30, 4, -4)), ("L2b", (224, 2, 0))]
    hin = [("L2b", (eb.P_X - 15, 34, 0)), ("L2b", (225, 28, 0)), ("L2b", (214, 14, 0)), ("L2b", (223, 2, 0))]
    xr = h3.R_BOT + sum(S.CABLE_Z)/2; zr = S.SHAFT_X - S.BODY_L/2 - S.PLUG_L          # V3.8b: Stecker unten (Wellenseite)
    K["S6 Rollservo (Servokabel)"] = [("L3", (xr, 0, zr + 0.5)), ("L3", (xr, 2.5, zr - 1.0)), ("L3", (xr, 10, zr - 0.5)), ("L3", (xr, 26, -6)),
        ("L3", (22, 34, 0)), ("L3", (0, 34, 4))] + hin
    xg = g2.GS_BOT + sum(S.CABLE_Z)/2; yg = -S.SHAFT_X + S.BODY_L/2 + S.PLUG_L      # V3.8b: Stecker an der +Y-Seite (Wellenseite)
    K["S7 Greiferservo (Servokabel)"] = [("L4", (xg, yg - 0.5, 0)), ("L4", (xg, yg + 4, 0)), ("L4", (21.5, 25, 0)), ("L4", (12, 25, 0))] + roll_schlaufe(pose) + [("L3", (60, 22, 14)),
        ("L3", (54, 26, 22)), ("L3", (46, 27, 25)), ("L3", (38, 27, 24)), ("L3", (28, 30, 20)), ("L3", (10, 34, 8)), ("L3", (0, 34, 4))] + hin
    # V3.6 Kamera-USB (Arducam B0468, ZHR-4 hinten): hinter der Halterplatte nach hinten ueber den Fuss, dann parallel
    # zum Servobus bis in die Basis und durch den USB-Durchlass (195 Grad) zum Laptop
    a = math.radians(195)
    K["U Kamera-USB"] = ([("L3", (37, 0, 38)), ("L3", (30, 0, 36)), ("L3", (24, 0, 31)), ("L3", (14, 0, 29)), ("L3", (8, 16, 26)),
        ("L3", (5, 30, 14)), ("L3", (0, 34, 4))] + hin[:2] + [("L2b", (205, 25, 3))]          # ueber dem Wandler vorbei
        + list(reversed(K["K7 Unterarm-Drehservo - Wandler"]))[2:]
        + list(reversed(K["K6 Ellbogen A - Unterarm-Drehservo"]))[1:] + list(reversed(K["K5 Ellbogen B - A"]))[1:]
        + list(reversed(K["K4 Schulter - Ellbogen B"]))[1:-1]
        + [("B", (-31.9, 35, 30.5)), ("B", (33.1, 35, 30.5))]                                    # wie K3 ueber die Wange
        + list(reversed(K["K2 Basis - Schulter vorne"]))[1:-3]
        + [("W", (10, -20, -50)), ("W", (-24, -32, -46)), ("W", (-60, -32, -46)), ("W", (-68, -22, -46)),   # am Treiber vorbei
           ("W", (80*math.cos(a), 80*math.sin(a), -46))])
    return K

def punkte(pose, pts):
    F = frames(pose)
    out = []
    for fr, p in pts:
        q = gp_Pnt(*p).Transformed(F[fr])
        out.append((q.X(), q.Y(), q.Z()))
    return out

def laenge(P):
    return sum(math.dist(a, b) for a, b in zip(P[:-1], P[1:]))

def rohr(P, r=R_CABLE):
    s = None
    for a, b in zip(P[:-1], P[1:]):
        d = cq.Vector(*b) - cq.Vector(*a)
        if d.Length < 1e-6: continue
        c = cq.Solid.makeCylinder(r, d.Length, cq.Vector(*a), d.normalized())
        s = c if s is None else s.fuse(c)
    for p in P[1:-1]:
        s = s.fuse(cq.Solid.makeSphere(r, cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90))
    return s.clean()

R_SERVOKABEL = 1.3                  # V3.8b: STS3032-Kabel (3 Adern, duenn)

def koerper(pose):
    return [(n, rohr(punkte(pose, pts), R_SERVOKABEL if n.startswith("S") else R_CABLE)) for n, pts in kabel(pose).items()]

def posen():
    import kin
    carry = KING_H + 15 + 0.5*KING_H; pick = 0.5*0.53*KING_H
    out = []
    for c in (0, 3, 7):
        for r in (0, 3, 7):
            for h in (carry, pick):
                p = list(G.pose_from_target(*kin.target(c, r, h)))
                for a4 in (-math.pi/2, 0.0, math.pi/2):
                    q = list(p); q[3] = a4; out.append(tuple(q))
    return out

if __name__ == "__main__":
    import sys
    P = posen()
    L = {}
    for p in P:
        for n, pts in kabel(p).items():
            L[n] = max(L.get(n, 0), laenge(punkte(p, pts)))
    print("Kabellaengen (max. ueber", len(P), "Posen, ohne Zuschlag):")
    for n, v in L.items(): print(f"  {n:38s} {v:6.0f} mm")
    if "--kollision" in sys.argv:
        IGN = {"K1 Treiber - Basisservo": {"servo_basis"}, "K2 Basis - Schulter vorne": {"servo_basis", "servo_schulter2"},
               "K3 Schulter vorne - hinten": {"servo_schulter", "servo_schulter2"},
               "K4 Schulter - Ellbogen B": {"servo_schulter", "servo_ellbogen2"},
               "K5 Ellbogen B - A": {"servo_ellbogen", "servo_ellbogen2"},
               "K6 Ellbogen A - Unterarm-Drehservo": {"servo_ellbogen", "servo_unterarm"},
               "K7 Unterarm-Drehservo - Wandler": {"servo_unterarm"},
               "S5 Nickservo (Servokabel)": {"servo_nicken"}, "S6 Rollservo (Servokabel)": {"servo_rollen"},
               "S7 Greiferservo (Servokabel)": {"servo_greifer"}}
        import kin
        carry = KING_H + 15 + 0.5*KING_H
        for tgt in [(4, 3), (0, 7), (7, 0)]:
            pose = G.pose_from_target(*kin.target(*tgt, carry))
            items = G.assemble(*pose)
            for n, k in koerper(pose):
                hits = []
                kb = k.BoundingBox()
                for m, s in items:
                    if m in IGN.get(n, ()): continue
                    sb = s.BoundingBox()
                    if kb.xmax < sb.xmin or sb.xmax < kb.xmin or kb.ymax < sb.ymin or sb.ymax < kb.ymin or kb.zmax < sb.zmin or sb.zmax < kb.zmin: continue
                    v = k.intersect(s).Volume()
                    if v > 0.5: hits.append((m, round(v, 1)))
                print(tgt, n, hits or "-", flush=True)
