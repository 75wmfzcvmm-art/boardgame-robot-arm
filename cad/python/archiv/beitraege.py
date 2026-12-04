"""Anteile der einzelnen Teile am Ellbogen- und Schultermoment in der ungünstigsten Arbeitspose."""
import math, cadquery as cq, gesamt as G, kin, momente as M
from params import *
pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
# ungünstigste Pose suchen (senkrecht, wie in momente.py)
worst = None
for r in range(8):
    for f in (0, 3):
        for z in (pick, carry):
            x, y, zz = kin.target(f, r, z)
            gel = kin.gelenke(math.hypot(x, y), 0.0, zz, "senkrecht")
            s, e, w = M.momente(gel)
            if worst is None or e > worst[1][1]: worst = (gel, (s, e, w), (f, r, z))
gel, (s, e, w), (f, r, z) = worst
print(f"Ungünstigste Pose: Feld {'abcdefgh'[f]}{r+1}, {'tragen' if z == carry else 'greifen'}; Schulter {s:.1f}, Ellbogen {e:.1f} kg*cm")
yaw, a1, a2, a3, a4 = gel
items = dict(G.assemble(0.0, a1, a2, a3, a4))
E = (SHOULDER[0] + L1*math.cos(a1), SHOULDER[1] + L1*math.sin(a1))
W = (E[0] + L2*math.cos(a1+a2), 0)
rows = []
for k in M.ORDER[M.ORDER.index("u_h"):]:
    sh = items[k]; m = M.masse(k, sh)
    x = (cq.Shape.centerOfMass(sh) if k.startswith("servo") else sh.Center()).x
    rows.append((k, m, (x - E[0]), m*(x - E[0])/1e4, m*(x - SHOULDER[0])/1e4))
gx = W[0] + L_GRIP*math.cos(a1+a2+a3)
rows.append(("Figur", 50.0, gx - E[0], 50*(gx - E[0])/1e4, 50*(gx - SHOULDER[0])/1e4))
print(f"{'Teil':16s} {'Masse g':>8s} {'Hebel mm':>9s} {'Ellbogen kg*cm':>15s} {'Schulter kg*cm':>15s}")
for k, m, h, me, ms in sorted(rows, key=lambda t: -t[3]):
    print(f"{k:16s} {m:8.0f} {h:9.0f} {me:15.2f} {ms:15.2f}")
print("Hebel Handgelenkachse ab Ellbogen:", round(W[0]-E[0]), "mm")
