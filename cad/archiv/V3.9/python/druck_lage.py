import sys, os, numpy as np, trimesh
from trimesh.graph import connected_components
import druckcheck as DC
LAGE = {"T0-1":"+Z","T0-2":"-Z","T0-5":"-Z","T1-1":"+Z","T1-2":"+Y","T1-3":"-Y","T1-4":"-Z","T1-5":"-Z","T1-7":"+Z","T1-8":"+Z","T1-6":"+Z","T2-1":"-Y","T2-2":"+Z","T2-3":"+Z",
        "T2-4":"-X","T2-5":"+X","T3-1":"-Y","T3-2":"+Y","T3-3":"-X","T3-3a":"+X","T4-1":"+Z","T4-2":"-Y","T4-3":"-X","T4-4":"+Y","T4-5":"-X","T4-6":"-X",
        "T4-7":"+Z","T4-8":"+Z","T5-1":"+Y","T5-2":"-Y","T6-1":"-Y","T6-2":"+Y","T6-3":"-X","T6-4":"-X"}
def patches(path, d, nmax=5):
    m0 = trimesh.load(path, force="mesh"); m0.merge_vertices()
    R = DC.rot_down(DC.DIRS[d]); m = m0.copy(); m.apply_transform(R)
    n = m.face_normals; A = m.area_faces; z0 = m.bounds[0][2]
    fz = m.vertices[m.faces][:, :, 2]
    bed = (n[:, 2] < -0.99) & (fz.max(axis=1) < z0 + 0.05)
    oh = (n[:, 2] < -DC.COS45) & ~bed
    idx = np.where(oh)[0]; out = []
    if len(idx):
        adj = m.face_adjacency; mask = oh[adj[:, 0]] & oh[adj[:, 1]]
        for c in connected_components(adj[mask], nodes=idx, min_len=1):
            c = np.asarray(c)
            p0 = m0.vertices[m0.faces[c]].reshape(-1, 3)
            ext = p0.max(0) - p0.min(0)
            out.append((A[c].sum(), p0.mean(0), ext, (n[c][:, 2] < -0.99).mean(), m.vertices[m.faces[c]].reshape(-1,3)[:,2].mean()-z0))
    out.sort(key=lambda t: -t[0])
    return A[oh].sum(), A[bed].sum(), m.extents, out[:nmax]
if __name__ == "__main__":
    folder = sys.argv[1]
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".stl"): continue
        d = LAGE.get(f.split("_")[0], LAGE.get(f[:4]))
        tot, bed, ext, ps = patches(os.path.join(folder, f), d)
        print(f"\n{f}  Lage {d} unten, Ueberhang {tot:.0f} mm2, Bett {bed:.0f} mm2, Hoehe {ext[2]:.0f}")
        for a, c, e, fb, h in ps:
            if a < 20: continue
            print(f"   {a:6.0f} mm2  Mitte {np.round(c,1)}  Ausdehnung {np.round(e,1)}  waagrecht {fb:.0%}  Hoehe {h:.0f}")
