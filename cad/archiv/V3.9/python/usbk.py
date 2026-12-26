import kabel as KB, gesamt as G, kin
from params import *
carry = KING_H + 15 + 0.5*KING_H
for tgt in [(4,3),(0,7),(7,0)]:
    pose = G.pose_from_target(*kin.target(*tgt, carry))
    items = G.assemble(*pose)
    k = KB.rohr(KB.punkte(pose, KB.kabel(pose)["U Kamera-USB"]), r=1.8)
    kb = k.BoundingBox(); hits=[]
    for m, s in items:
        sb = s.BoundingBox()
        if kb.xmax < sb.xmin or sb.xmax < kb.xmin or kb.ymax < sb.ymin or sb.ymax < kb.ymin or kb.zmax < sb.zmin or sb.zmax < kb.zmin: continue
        v = k.intersect(s).Volume()
        if v > 0.5: hits.append((m, round(v,1)))
    print(tgt, hits or "-", flush=True)
P = KB.posen(); L = 0
for p in P: L = max(L, KB.laenge(KB.punkte(p, KB.kabel(p)["U Kamera-USB"])))
print("USB", round(L))
