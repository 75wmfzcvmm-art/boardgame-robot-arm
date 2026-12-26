import math, time, gesamt as G, kin
from params import *
pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
FIX = {"grundplatte","wange_r","wange_l","servohalter","servohalter2","schiene","schiene2","scheibe40","scheibe40_2","welle","gehaeuse_r","gehaeuse_l",
       "servo_schulter","servo_schulter2"}
env = [(n, s) for n, s, c in G.umgebung()]
def check(name, tgt, modus="senkrecht", roll=0.0, figs=None, a4=0.0):
    t0 = time.time()
    try:
        p = list(G.pose_from_target(*tgt, modus=modus, roll=roll))
    except ValueError as e:
        print(f"{name:28s} {e}", flush=True); return None
    p[3] = a4
    items = G.assemble(*p)
    col = G.kollisionen(items, G.IGNORE)
    armi = [(n, s) for n, s in items if n not in FIX]
    others = env + (figs or [])
    ce = [c for c in G.kollisionen(armi + others) if c[0] in dict(armi) and c[1] in dict(others)]
    print(f"{name:28s} {[round(math.degrees(a)) for a in p]}  intern: {col or '-'}  Brett/Figuren: {ce or '-'}  ({time.time()-t0:.0f}s)", flush=True)
    return col, ce

if __name__ == "__main__":
    print("Gelenke: Basis, Schulter, Ellbogen, Unterarm-Drehen, Nicken, Rollen")
    allfigs = lambda skip: [(n, s) for n, s, c in G.figuren(skip=skip)]
    for nm, (f, r), z in [("a8 greifen", (0,7), pick), ("h8 tragen", (7,7), carry), ("a1 greifen", (0,0), pick),
                          ("d1 greifen", (3,0), pick), ("d1 tragen", (3,0), carry), ("e2 greifen", (4,1), pick)]:
        check(nm + " senkrecht", kin.target(f, r, z), figs=allfigs({(f, r)}) if "greifen" in nm else None)
    check("Ablage senkrecht", (BOARD_EDGE+4*SQUARE, 4*SQUARE+60, BOARD_Z+carry))
    check("e2 greifen, Rollen 45", kin.target(4,1,pick), roll=math.radians(45), figs=allfigs({(4,1)}))
    for r in range(8):
        try:
            kin.ik(*kin.target(4, r, pick), modus="waagrecht"); ok = "ja"
        except ValueError: ok = "nein"
        print(f"waagrecht erreichbar Reihe {r+1}: {ok}", flush=True)
    for r in range(0, 6):
        check(f"e{r+1} waagrecht (frei)", kin.target(4,r,pick), modus="waagrecht")
    check("e5 waagrecht, Grundreihen", kin.target(4,4,pick), modus="waagrecht", figs=[(n,s) for n,s,c in G.figuren() if n.endswith(("0","7"))])
    check("h8 waagrecht", kin.target(7,7,pick), modus="waagrecht")
    check("e4 senkrecht, Unterarm 90", kin.target(4,3,carry), a4=math.radians(90))
