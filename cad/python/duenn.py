import sys, os, numpy as np, trimesh, druckcheck as DC
folder = sys.argv[1]
for f in sys.argv[2:]:
    m = trimesh.load(os.path.join(folder, f), force="mesh"); m.merge_vertices()
    pts, fi = trimesh.sample.sample_surface_even(m, 20000)
    nrm = m.face_normals[fi]; o = pts - nrm*0.01
    loc, ri, _ = m.ray.intersects_location(o, -nrm, multiple_hits=False)
    t = np.full(len(pts), np.inf); t[ri] = np.linalg.norm(loc - o[ri], axis=1)
    sel = t < 0.9
    print(f"\n{f}: {sel.sum()} Punkte < 0,9 mm (von {len(pts)})")
    if sel.sum() == 0: continue
    P = pts[sel]; T = t[sel]
    # grob clustern auf 5-mm-Raster
    keys = np.round(P/5).astype(int)
    u, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    order = np.argsort(-cnt)[:6]
    for i in order:
        q = P[inv.ravel() == i]; tt = T[inv.ravel() == i]
        print(f"   bei {np.round(q.mean(0),1)}  n={cnt[i]}  min {tt.min():.2f} mm")
