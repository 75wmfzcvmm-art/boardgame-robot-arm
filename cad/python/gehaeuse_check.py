"""Pruefung Schultergehaeuse: Kollision ueber den Arbeitsbereich (alle 64 Felder, 2 Hoehen) und Extremlagen,
Montageweg (Haelften seitlich aufschieben)."""
import math, time, cadquery as cq, gesamt as G, kin
from params import *
t0 = time.time()
GH = ("gehaeuse_r", "gehaeuse_l")
def check(p, tag, res):
    items = G.assemble(*p)
    d = dict(items)
    for nm in GH:
        s = d[nm]; bb = s.BoundingBox()
        for k, sh in items:
            if k in GH: continue
            b = sh.BoundingBox()
            if b.xmax < bb.xmin or bb.xmax < b.xmin or b.ymax < bb.ymin or bb.ymax < b.ymin or b.zmax < bb.zmin or bb.zmax < b.zmin: continue
            v = s.intersect(sh).Volume()
            if v > 0.3: res.setdefault((nm, k), []).append((tag, round(v, 1)))
res = {}
n = 0
for f in range(8):
    for r in range(8):
        for z in (0.0, KING_H + 15 + 0.5*KING_H):
            try: p = kin.gelenke(*kin.target(f, r, z), "senkrecht", 0.0)
            except Exception: continue
            check(p, f"{f}{r}z{int(z)}", res); n += 1
for a1d in (12, 18.6, 45, 88.1, 101.6, 108):
    for a2d in (-157, -120, -60, 0, 60, 120, 157):
        check((0.0, math.radians(a1d), math.radians(a2d), 0, 0, 0), f"a1 {a1d} a2 {a2d}", res); n += 1
print(f"{n} Posen, {time.time()-t0:.0f} s")
for k, v in sorted(res.items()): print("KOLLISION", k, v[:4], "..." if len(v) > 4 else "")
if not res: print("keine Kollision")
# Montageweg: Haelfte aus Y +-120 in 5-mm-Schritten auf Endlage schieben (Arm bei 45 Grad)
P = G.parts(); items = dict(G.assemble(0.0, math.radians(45), math.radians(-60)))
fixed = [(k, s) for k, s in items.items() if k not in GH]
for nm, sg in (("gehaeuse_r", 1), ("gehaeuse_l", -1)):
    hits = set()
    for dy in range(0, 121, 5):
        s = items[nm].translate(cq.Vector(0, sg*dy, 0)); bb = s.BoundingBox()
        for k, sh in fixed:
            b = sh.BoundingBox()
            if b.xmax < bb.xmin or bb.xmax < b.xmin or b.ymax < bb.ymin or bb.ymax < b.ymin or b.zmax < bb.zmin or bb.zmax < b.zmin: continue
            if s.intersect(sh).Volume() > 0.3: hits.add((k, dy))
    print("Montage", nm, sorted(hits) if hits else "frei")
print(f"{time.time()-t0:.0f} s")
