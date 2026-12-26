import sys, math, importlib, cadquery as cq, gesamt as G, kin, kamera as K
from params import *
from gesamt import place
K.SEITE = int(sys.argv[1]); K.CAM_TILT = float(sys.argv[2])
halter = K.kamera_halter().val(); cam = K.kamera_dummy()
print("valid", halter.isValid(), round(halter.Volume()/1000,1), "cm3")
P = G.parts()
print("Halter vs Hand", round(halter.intersect(P["hand"]).Volume(),1), "Kamera vs Hand", round(cam.intersect(P["hand"]).Volume(),1))
carry = KING_H + 15 + 0.5*KING_H; pick = 0.5*0.53*KING_H
env = [(n, s) for n, s, c in G.umgebung()]
bad = {}
poses = []
for c in range(0,8,1):
    for r in range(0,8,1):
        for h in (pick, carry):
            poses.append(("s", c, r, h))
for r in range(4, 8):
    poses.append(("w", 4, r, pick))
n=0
for m, c, r, h in poses:
    try: p = G.pose_from_target(*kin.target(c, r, h), modus="senkrecht" if m=="s" else "waagrecht")
    except Exception: continue
    F = G.frames(*p); L3T = F[4]
    hp, cp = place(halter, L3T), place(cam, L3T)
    items = G.assemble(*p) + env
    for nm, s in items:
        if nm in ("hand","kam_halter","kamera"): continue
        for kn, ks in (("halter", hp), ("kamera", cp)):
            bb1, bb2 = ks.BoundingBox(), s.BoundingBox()
            if bb1.xmax < bb2.xmin or bb2.xmax < bb1.xmin or bb1.ymax < bb2.ymin or bb2.ymax < bb1.ymin or bb1.zmax < bb2.zmin or bb2.zmax < bb1.zmin: continue
            v = ks.intersect(s).Volume()
            if v > 1: bad.setdefault((kn, nm), []).append(f"{m}{'abcdefgh'[c]}{r+1}{'g' if h==pick else 't'}")
    n+=1
print("Posen", n)
for k, v in bad.items(): print(k, len(v), v[:8])
