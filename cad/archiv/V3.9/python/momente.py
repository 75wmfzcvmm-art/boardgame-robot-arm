"""V3: Statische Gelenkmomente (Vektorrechnung um jede Gelenkachse), ganzes Brett, beide Greifarten."""
import math, cadquery as cq, gesamt as G, kin
from OCP.gp import gp_Pnt, gp_Dir
from params import *
FILL, RHO_P, RHO_AL = 0.5, 1.27e-3, 2.70e-3
SHELLS = ("oa_l","oa_r","uah_l","uah_r","abd_l","abd_r","ritzel","zst_o","zst_u","finger_o","finger_u")
GROUPS = [["nabe","kopf_l","kopf_r","abd_l","abd_r","scheibe_ea","scheibe_eb","lager_el","lager_er","oa_l","oa_r","servo_ellbogen","servo_ellbogen2"],
          ["ua_l","ua_r","welle_e","uah_l","uah_r","servo_unterarm","lager"], ["ua_v","zapfen","servo_nicken","stift"],
          ["hand","zinke","servo_rollen","lager_roll","lager_nick","kam_halter","kamera"], ["g_basis","g_fuehrung","ritzel","zst_o","zst_u","finger_o","finger_u","servo_greifer","rollflansch"]]
JOINTS = ["Schulter", "Ellbogen", "Unterarm-Drehen", "Nicken", "Rollen"]
SERVO_PER_JOINT = {"Schulter": 2*3, "Ellbogen": 2*1.5}           # 2 Servos, Schulter zusaetzlich 1:3
_m = {}
def masse(k, s):
    if k not in _m:
        if k.startswith("servo"):
            _m[k] = 20.6 if k in ("servo_nicken","servo_rollen","servo_greifer") else 55.0
        elif k == "kamera": _m[k] = 15.0     # Arducam B0468 Platine + Objektiv (geschaetzt, nachwiegen)
        elif k == "lager": _m[k] = 26.0
        elif k.startswith("lager_e") or k == "lager_nick": _m[k] = 12.0
        elif k == "lager_roll": _m[k] = 18.0
        elif k == "stift": _m[k] = s.Volume()*7.85e-3
        elif k == "welle_e": _m[k] = s.Volume()*7.85e-3
        else: _m[k] = s.Volume()*(RHO_AL if k.startswith("rohr") else RHO_P*(1.0 if k in SHELLS else FILL))
    return _m[k]

def momente(gel, figur=50.0):
    items = dict(G.assemble(*gel))
    fr = G.frames(*gel)
    axes = [(fr[1], (0,1,0), 0.0), (fr[1], (0,1,0), L1), (fr[2], (1,0,0), 0.0), (fr[4], (0,1,0), 0.0), (fr[5], (1,0,0), 0.0)]
    # Massenpunkte
    pts = []
    for gi, grp in enumerate(GROUPS):
        for k in grp:
            s = items[k]; c = cq.Shape.centerOfMass(s); pts.append((gi, masse(k, s), (c.x, c.y, c.z)))
    gp = gp_Pnt(h3_grip[0], 0, h3_grip[1]).Transformed(fr[5])
    pts.append((4, figur, (gp.X(), gp.Y(), gp.Z())))
    res = []
    for j, (T, d, xoff) in enumerate(axes):
        p = gp_Pnt(xoff, 0, 0).Transformed(T); a = gp_Dir(*d).Transformed(T)
        M = 0.0
        for gi, m, (x, y, z) in pts:
            if gi < j: continue
            rx, ry, rz = x - p.X(), y - p.Y(), z - p.Z()
            # (r x (0,0,-m)) . a
            M += m*(-ry*a.X() + rx*a.Y())
        res.append(abs(M)/1e4)
    return res

import greifer2
h3_grip = (greifer2.GRIP_X, greifer2.GRIP_ZOFF)

if __name__ == "__main__":
    pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
    out = {}
    for modus, ranks in (("senkrecht", range(8)), ("waagrecht", range(3, 8))):
        mx = [0]*5
        for r in ranks:
            for f in (0, 3, 7):
                for z in (pick, carry):
                    if modus == "waagrecht" and z == carry: continue
                    x, y, zz = kin.target(f, r, z)
                    try: gel = kin.gelenke(x, y, zz, modus)
                    except ValueError: continue
                    mx = [max(a, b) for a, b in zip(mx, momente(gel))]
        out[modus] = mx
        print(modus, ", ".join(f"{n} {v:.2f}" for n, v in zip(JOINTS, mx)) + " kg*cm", flush=True)
    # Unterarm 90 Grad verdreht (ungünstigster Fall fuer das Drehgelenk und das Nicken quer)
    x, y, zz = kin.target(4, 3, carry); gel = list(kin.gelenke(x, y, zz)); gel[3] = math.radians(90)
    print("Unterarm 90:", ", ".join(f"{n} {v:.2f}" for n, v in zip(JOINTS, momente(gel))))
    print("Massen g:", {k: round(v, 1) for k, v in _m.items()}, "Summe bewegt:", round(sum(_m.values())))
