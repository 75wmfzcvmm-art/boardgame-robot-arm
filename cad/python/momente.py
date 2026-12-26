"""Massen (Druckteile mit geschaetztem Fuellgrad) und statische Gelenkmomente ueber alle Felder."""
import math, gesamt as G, kin
from arm import *
RHO = 1.27e-3
# Anteil des Vollvolumens nach Slicer-Einstellung (duenne Waende sind voll, dicke Koerper teils Gyroid)
FUELL = {"rad_s": .72, "rad_e": .72, "drehscheibe": .6, "lagerturm": .75, "g_ritzel": 1, "zst_o": 1, "zst_u": 1, "finger_o": .8, "finger_u": .8}
def masse(k, s):
    g, f, art, n = s
    if art == "servo": return 55.0 if "3215" in n else 20.6
    if art == "lager": return 26.0 if "6806" in n else 18.0
    if k == "kamera": return 15.0
    if k == "wandler": return 5.0
    if k == "verteiler": return 6.0
    if k == "treiber": return 25.0
    return f.Volume()*RHO*FUELL.get(k, 0.88)
SCHRAUBEN = {"B": 30, "L1": 28, "L2": 22, "L2b": 14, "L3": 8, "L4": 9}         # Schrauben, Einsaetze, Kabel je Glied (g), geschaetzt
def punkte():
    A = G.alle((0, 0, 0, 0, 0, 0)); R = {}
    for k, s in A.items():
        m = masse(k, s); c = cq.Shape.centerOfMass(s[1]); R.setdefault(s[0], []).append((m, c.x, c.y, c.z, k))
    out = {}
    for g, L in R.items():
        M = sum(l[0] for l in L); c = [sum(l[0]*l[i] for l in L)/M for i in (1, 2, 3)]; z = SCHRAUBEN.get(g, 0)
        out[g] = (M + z, *c)
    return out, {k: masse(k, s) for k, s in A.items()}
ORD = ["B", "L1", "L2", "L2b", "L3", "L4"]
def momente(pose, P, figur=50.0):
    F = G.frames(*pose); Q = {g: (P[g][0], pt(F[g], P[g][1:])) for g in ORD}
    pf = pt(F["L4"], (L_GRIP - 55.0, 0, 0))
    def M(ax_p, ax_d, gl):
        s = 0
        for m, (x, y, z) in [Q[g] for g in ORD if ORD.index(g) >= ORD.index(gl)] + [(figur, pf)]:
            rx, ry_ = x - ax_p[0], y - ax_p[1]; s += m*(-ry_*ax_d[0] + rx*ax_d[1])        # (r x -m z).d
        return s/1e4
    def ax(f, p, d): o = pt(F[f], p); q = pt(F[f], tuple(a + b for a, b in zip(p, d))); return o, tuple(b - a for a, b in zip(o, q))
    r = {}
    for n, (f, p, d, gl) in {"Schulter": ("L1", (0, 0, 0), (0, 1, 0), "L1"), "Ellbogen": ("L2", (0, 0, 0), (0, 1, 0), "L2"), "Drehen": ("L2b", (0, 0, 0), (1, 0, 0), "L2b"), "Nicken": ("L3", (0, 0, 0), (0, 1, 0), "L3")}.items():
        o, a = ax(f, p, d); r[n] = M(o, a, gl)
    return r
if __name__ == "__main__":
    P, m = punkte()
    for g in P: print(g, [round(v, 1) for v in P[g]])
    print("bewegt ab Schulter:", round(sum(P[g][0] for g in ORD[1:])), "g ohne Figur")
    print({k: round(v) for k, v in sorted(m.items(), key=lambda t: -t[1])})
    R = {}; w = {}
    for modus in ("senkrecht", "waagrecht"):
        for f in range(8):
            for r in range(8):
                for h in (12, G.PICK, G.CARRY):
                    if modus == "waagrecht" and (h != G.PICK or r < 4): continue
                    try: p = kin.gelenke(*kin.target(f, r, h), modus)
                    except ValueError as e: print("!", f, r, h, e); continue
                    for n, v in momente(p, P).items(): R.setdefault((modus, n), []).append(v)
                    for i, n in ((1, "J2"), (2, "J3"), (4, "J5")): w.setdefault((modus, n), []).append(math.degrees(p[i]))
    for k, v in R.items(): print(k, "min %.2f max %.2f kg cm" % (min(v), max(v)))
    for k, v in w.items(): print(k, "%.1f .. %.1f Grad" % (min(v), max(v)))
    S = max(map(abs, R[("senkrecht", "Schulter")])); E = max(map(abs, R[("senkrecht", "Ellbogen")]))
    print("je Servo: Schulter %.2f, Ellbogen %.2f" % (S/I_S/2, E/I_E), "Zahnkraft Schulter je Ritzel %.0f N, Ellbogen %.0f N" % (S*0.0981/2/0.0405, E*0.0981/0.027))
