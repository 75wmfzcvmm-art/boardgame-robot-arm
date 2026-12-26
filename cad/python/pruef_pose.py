"""Kollisionen ueber den ganzen Arbeitsbereich. Schnell: Netze + FCL-Ersatz ueber OCC nur fuer nahe Paare."""
import sys, math, time, multiprocessing as mp, gesamt as G, kin
from arm import *
GL = {"W":0,"B":1,"L1":2,"L2":3,"L2b":4,"L3":5,"L4":6}
def posen():
    out = []
    for f in range(8):
        for r in range(8):
            for h in ("tief", "greif", "trag"):
                hh = {"tief": 12, "greif": G.PICK, "trag": G.CARRY}[h]
                if h == "tief" and (f + r) % 2: continue
                out.append((f"{'abcdefgh'[f]}{r+1}/{h}", kin.gelenke(*kin.target(f, r, hh), roll=math.radians(0 if (f+r) % 2 else 45))))
    for f in range(8):
        for r in range(6, 8): out.append((f"{'abcdefgh'[f]}{r+1}/seitlich", kin.gelenke(*kin.target(f, r, G.PICK), "waagrecht")))
    for y in (-300, 300):
        for x in (60, 180, 320):
            for z in (30, 160): 
                try: out.append((f"ablage{x},{y},{z}", kin.gelenke(x, y, BOARD_Z + z)))
                except ValueError as e: print("Ablage", x, y, z, e)
    p = kin.gelenke(*kin.target(4, 4, G.CARRY))
    for a4 in (-90, -45, 45, 90): q = list(p); q[3] = math.radians(a4); out.append((f"J4={a4}", tuple(q)))
    for a6 in (-90, 90, 150): q = list(p); q[5] = math.radians(a6); out.append((f"J6={a6}", tuple(q)))
    for a5 in (-95, 91): q = list(p); q[4] = math.radians(a5); out.append((f"J5={a5}", tuple(q)))
    out.append(("parken", (0, math.radians(95), math.radians(-150), 0, math.radians(-10), 0)))
    out.append(("gestreckt", (0, math.radians(30), math.radians(-15), 0, math.radians(-60), 0)))
    for j in (-110, 110): q = list(p); q[0] = math.radians(j); out.append((f"J1={j}", tuple(q)))
    for j in (-118, 118): q = list(p); q[0] = math.radians(j); out.append((f"ANSCHLAG J1={j} (muss beruehren)", tuple(q)))
    for j2, j3 in ((12, -8), (12, -60), (12, -155), (108, -8), (108, -160), (60, -160)): out.append((f"J2={j2} J3={j3}", (0, math.radians(j2), math.radians(j3), 0, math.radians(-20), 0)))
    out.append(("ANSCHLAG J2=5 (muss beruehren)", (0, math.radians(5), math.radians(-30), 0, 0, 0)))
    out.append(("parken_neu", (0, math.radians(100), math.radians(-155), 0, math.radians(-10), 0)))
    out.append(("kerze", (0, math.radians(90), math.radians(-10), 0, 0, 0)))
    return out
import netz as N
def test(a):
    n, p = a; return n, N.kollisionen(N.items(p))
if __name__ == "__main__":
    t = time.time(); p0 = (0, 1.2, -1.9, 0, -0.9, 0)
    print("Grundstellung, alle Paare:", N.kollisionen(N.items(p0), nur_glieder=False, tol=1.0), round(time.time() - t), "s", flush=True)
    P = posen()
    if len(sys.argv) > 1: P = P[::int(sys.argv[1])]
    with mp.get_context("fork").Pool(2) as pool:
        bad = [r for r in pool.imap_unordered(test, P) if r[1]]
    print(len(P), "Posen,", len(bad), "mit Beruehrung", round(time.time() - t), "s")
    for b in bad: print(b)
