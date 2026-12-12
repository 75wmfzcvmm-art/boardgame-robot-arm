import math, time, cadquery as cq, gesamt as G, kin
from params import *
t0 = time.time()
CH = ("wange_r", "wange_l", "gehaeuse_r", "gehaeuse_l", "grundplatte")
PAIRS_OK = {frozenset(p) for p in (("wange_r","grundplatte"),("wange_l","grundplatte"),("gehaeuse_r","grundplatte"),("gehaeuse_l","grundplatte"),
            ("gehaeuse_r","gehaeuse_l"),("gehaeuse_r","wange_r"),("gehaeuse_l","wange_l"))}
res = {}; n = 0
poses = []
for f in range(0, 8, 2):
    for r in range(0, 8, 2):
        for z in (0.0, KING_H + 15 + 0.5*KING_H):
            try: poses.append((f"{f}{r}z{int(z)}", kin.gelenke(*kin.target(f, r, z), "senkrecht", 0.0)))
            except Exception: pass
for a1d in (12, 18.6, 60, 101.6):
    for a2d in (-157, -90, 0, 90):
        poses.append((f"a1 {a1d} a2 {a2d}", (0.0, math.radians(a1d), math.radians(a2d), 0, 0, 0)))
for tag, p in poses:
    items = G.assemble(*p); n += 1
    d = dict(items)
    for nm in CH:
        s = d[nm]; bb = s.BoundingBox()
        for k, sh in items:
            if k == nm or frozenset((k, nm)) in PAIRS_OK: continue
            b = sh.BoundingBox()
            if b.xmax < bb.xmin or bb.xmax < b.xmin or b.ymax < bb.ymin or bb.ymax < b.ymin or b.zmax < bb.zmin or bb.zmax < b.zmin: continue
            v = s.intersect(sh).Volume()
            if v > 0.3: res.setdefault(tuple(sorted((nm, k))), []).append((tag, round(v, 1)))
print(f"{n} Posen, {time.time()-t0:.0f} s")
for k, v in sorted(res.items()): print("KOLLISION", k, v[:3], len(v))
if not res: print("keine Kollision")
# Kontakt Gehaeuse-Wange und Grundplatte-Wange (duerfen sich beruehren, aber nicht durchdringen)
d = dict(G.assemble(*poses[0][1]))
for a, b in (("gehaeuse_r","wange_r"),("gehaeuse_l","wange_l"),("wange_r","grundplatte"),("wange_l","grundplatte"),("gehaeuse_r","grundplatte"),("gehaeuse_l","grundplatte")):
    print(a, b, "Durchdringung %.2f mm3" % d[a].intersect(d[b]).Volume())
