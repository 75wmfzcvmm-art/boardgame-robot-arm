"""V3.6 Teileuebersicht: Bauraum (Centauri Carbon 256^3), Volumen, Stuetzvolumen, duenne Waende in Drucklage."""
import sys, os, numpy as np, trimesh, druckcheck as DC, druck_lage as DL, stuetz as ST
DL.LAGE.update({"T0-3": "+Z", "T4-9": "-Z"})
folder = sys.argv[1]
for f in sorted(os.listdir(folder)):
    if not f.endswith(".stl"): continue
    m = trimesh.load(os.path.join(folder, f), force="mesh"); m.merge_vertices()
    d = DL.LAGE.get(f[:4], "-Z")
    mm = m.copy(); mm.apply_transform(DC.rot_down(DC.DIRS[d]))
    e = mm.extents
    sv, sa = ST.stuetzvolumen(m, d)
    t = DC.wanddicke(mm, 3000); t = t[np.isfinite(t)]
    fit = "ok" if max(e[0], e[1]) <= 256 and e[2] <= 256 else ("diag" if np.hypot(e[0], e[1]) < 350 and min(e[0],e[1]) < 200 else "ZU GROSS")
    print(f"{f[:46]:46s} {d:3s} {e[0]:5.0f}x{e[1]:4.0f}x{e[2]:4.0f} {fit:4s} V {m.volume/1000:6.1f} cm3  Stuetz {sv:5.1f} cm3  <1,2mm {np.mean(t<1.2)*100:4.1f}%  wd1% {np.percentile(t,1):.2f}", flush=True)
