"""Druckgerechtheit: beste Lage, Ueberhaenge > 45 Grad, Bruecken, duenne Waende, scharfe Kanten. Eingabe: STL-Ordner."""
import sys, os, json, numpy as np, trimesh
from trimesh.graph import connected_components

DIRS = {"-Z": (0, 0, -1), "+Z": (0, 0, 1), "-X": (-1, 0, 0), "+X": (1, 0, 0), "-Y": (0, -1, 0), "+Y": (0, 1, 0)}
COS45 = np.cos(np.radians(45))

def rot_down(d):
    """Rotation, die d auf -Z dreht."""
    return trimesh.geometry.align_vectors(np.array(d, float), np.array([0, 0, -1.0]))

def analyse(m, d):
    m = m.copy(); m.apply_transform(rot_down(d))
    n = m.face_normals; A = m.area_faces
    z0 = m.bounds[0][2]
    fz = m.vertices[m.faces][:, :, 2]
    bed = (n[:, 2] < -0.99) & (fz.max(axis=1) < z0 + 0.05)
    oh = (n[:, 2] < -COS45) & ~bed
    br = oh & (n[:, 2] < -0.99)
    res = {"bed": A[bed].sum(), "oh": A[oh].sum(), "bruecke": A[br].sum(), "hoehe": m.extents[2]}
    # zusammenhaengende Ueberhangflaechen
    idx = np.where(oh)[0]
    patches = []
    if len(idx):
        adj = m.face_adjacency
        mask = oh[adj[:, 0]] & oh[adj[:, 1]]
        comps = connected_components(adj[mask], nodes=idx, min_len=1)
        for c in comps:
            c = np.asarray(c)
            pts = m.vertices[m.faces[c]].reshape(-1, 3)
            ext = pts.max(0) - pts.min(0)
            span = min(ext[0], ext[1])          # kleinere Spannweite in der Ebene ~ Brueckenlaenge
            patches.append((A[c].sum(), span, max(ext[0], ext[1]), pts.mean(0)[2] - z0, (n[c][:, 2] < -0.99).mean()))
    patches.sort(key=lambda p: -p[0])
    res["patches"] = patches
    return res, m

def wanddicke(m, n=4000):
    pts, fi = trimesh.sample.sample_surface_even(m, n)
    nrm = m.face_normals[fi]
    o = pts - nrm*0.01
    loc, ri, _ = m.ray.intersects_location(o, -nrm, multiple_hits=False)
    t = np.full(len(pts), np.inf)
    t[ri] = np.linalg.norm(loc - o[ri], axis=1)
    return t

def kanten(m):
    ang = np.degrees(m.face_adjacency_angles)
    conv = m.face_adjacency_convex
    e = m.vertices[m.face_adjacency_edges]
    L = np.linalg.norm(e[:, 0] - e[:, 1], axis=1)
    sharp = ang > 60
    return L[sharp & conv].sum(), L[sharp & ~conv].sum()

if __name__ == "__main__":
    folder = sys.argv[1]
    out = {}
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".stl"): continue
        m = trimesh.load(os.path.join(folder, f), force="mesh"); m.merge_vertices()
        rs = {k: analyse(m, d)[0] for k, d in DIRS.items()}
        best = min(rs, key=lambda k: rs[k]["oh"] - 0.05*rs[k]["bed"])
        r = rs[best]
        _, mb = analyse(m, DIRS[best])
        t = wanddicke(mb)
        thin = np.mean(t < 1.15)
        kv, kc = kanten(m)
        big = [p for p in r["patches"] if p[1] > 8.0 and p[0] > 15]
        out[f] = dict(best=best, oh=round(r["oh"]), bruecke=round(r["bruecke"]), bed=round(r["bed"]), hoehe=round(r["hoehe"], 1),
                      kritisch=[(round(a), round(s, 1), round(l, 1), round(z, 1), round(fb, 2)) for a, s, l, z, fb in big[:6]],
                      duenn_anteil=round(float(thin), 3), duenn_min=round(float(np.percentile(t[np.isfinite(t)], 1)), 2),
                      scharf_konvex=round(kv), scharf_konkav=round(kc),
                      alle={k: (round(v["oh"]), round(v["bed"])) for k, v in rs.items()})
        o = out[f]
        print(f"{f[:44]:44s} Lage {o['best']:3s} Ueberhang {o['oh']:5d} mm2 (Bruecke {o['bruecke']:5d}) Bett {o['bed']:5d}  "
              f"duenn<1,15: {o['duenn_anteil']*100:4.1f}%  scharf konkav {o['scharf_konkav']:4d} mm  kritisch {o['kritisch'][:3]}", flush=True)
    json.dump(out, open(os.path.join(folder, "..", "druckcheck.json"), "w"), indent=1)
