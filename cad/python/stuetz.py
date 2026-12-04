import sys, os, numpy as np, trimesh, druckcheck as DC
def stuetzvolumen(m0, d):
    m = m0.copy(); m.apply_transform(DC.rot_down(DC.DIRS[d]))
    n = m.face_normals; z0 = m.bounds[0][2]
    T = m.vertices[m.faces]
    oh = n[:, 2] < -DC.COS45
    c = T.mean(1)
    # nur Flaechen, unter denen kein Material liegt: Strahl nach unten
    idx = np.where(oh & (c[:, 2] > z0 + 0.3))[0]
    if len(idx) == 0: return 0.0, 0.0
    o = c[idx] - np.array([0, 0, 0.01])
    hit = m.ray.intersects_any(o, np.tile([0, 0, -1.0], (len(idx), 1)))
    loc, ri, _ = m.ray.intersects_location(o, np.tile([0, 0, -1.0], (len(idx), 1)), multiple_hits=False)
    h = c[idx][:, 2] - z0
    hh = h.copy()
    hh[ri] = o[ri][:, 2] - loc[:, 2]
    Ap = m.area_faces[idx]*np.abs(n[idx, 2])
    return float((Ap*hh).sum()/1000), float(Ap.sum())
if __name__ == "__main__":
    for f in sys.argv[2:]:
        m = trimesh.load(os.path.join(sys.argv[1], f), force="mesh"); m.merge_vertices()
        r = {d: stuetzvolumen(m, d) for d in DC.DIRS}
        print(f[:42], {d: f"{v[0]:.1f}cm3/{v[1]:.0f}mm2" for d, v in r.items()})
