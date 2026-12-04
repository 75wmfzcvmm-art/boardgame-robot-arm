"""Statische Gelenkmomente in realen Arbeitsposen (ganzes Brett, beide Greifarten)."""
import math, cadquery as cq, gesamt as G, kin
from params import *
FILL, RHO_P, RHO_AL = 0.5, 1.27e-3, 2.70e-3
SHELLS = ("oa_l","oa_r","ua_l","ua_r")
ORDER = ['nabe','rohr1','halter_e','oa_l','oa_r','servo_ellbogen','u_h','u_i','rohr2','halter_w','ua_l','ua_r',
         'servo_nicken','n_h','n_i','servo_rollen','gkoerper','backe','servo_greifer']
_m = {}
def masse(k, s):
    if k not in _m:
        _m[k] = 55.0 if k.startswith("servo") else s.Volume()*(RHO_AL if k.startswith("rohr") else RHO_P*(1.0 if k in SHELLS else FILL))
    return _m[k]

def momente(gel, figur=50.0, tgt=None):
    yaw, a1, a2, a3, a4 = gel
    items = dict(G.assemble(0.0, a1, a2, a3, a4))
    E = (SHOULDER[0] + L1*math.cos(a1), SHOULDER[1] + L1*math.sin(a1))
    W = (E[0] + L2*math.cos(a1+a2), E[1] + L2*math.sin(a1+a2))
    Ms = Me = Mw = 0.0
    for i, k in enumerate(ORDER):
        s = items[k]; m = masse(k, s)
        x = (cq.Shape.centerOfMass(s) if k.startswith("servo") else s.Center()).x
        Ms += m*(x - SHOULDER[0])
        if i >= ORDER.index("u_h"): Me += m*(x - E[0])
        if i >= ORDER.index("n_h"): Mw += m*(x - W[0])
    gx = W[0] + L_GRIP*math.cos(a1+a2+a3)
    Ms += figur*(gx - SHOULDER[0]); Me += figur*(gx - E[0]); Mw += figur*(gx - W[0])
    return abs(Ms)/1e4, abs(Me)/1e4, abs(Mw)/1e4

if __name__ == "__main__":
    pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
    res = {"senkrecht": [0,0,0], "waagrecht": [0,0,0]}
    for modus, ranks in (("senkrecht", range(8)), ("waagrecht", range(3, 8))):
        for r in ranks:
            for f in (0, 3):
                for z in (pick, carry):
                    if modus == "waagrecht" and z == carry: continue
                    x, y, zz = kin.target(f, r, z)
                    try: gel = kin.gelenke(math.hypot(x, y), 0.0, zz, modus)
                    except ValueError: continue
                    M = momente(gel)
                    res[modus] = [max(a, b) for a, b in zip(res[modus], M)]
    for k, (s, e, w) in res.items():
        print(f"{k:10s} max. Schulter {s:.1f} kg*cm (am Servo {s/3:.1f}), Ellbogen {e:.1f}, Nicken {w:.1f}")
    print("Massen:", {k: round(v) for k, v in _m.items()})
