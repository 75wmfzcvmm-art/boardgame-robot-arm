"""Schneidet jede STL in 0,2-mm-Schichten und meldet Inseln, die ohne Kontakt zur Schicht darunter beginnen (Druck in der Luft),
und freie Raender, die weiter als 2,5 mm ueber die Schicht darunter ragen und nicht beidseitig als Bruecke aufliegen."""
import sys, glob, os, numpy as np, trimesh
from shapely.ops import unary_union
from shapely.geometry import Polygon
O = "/home/claude/work/v4/out/STL"
def schichten(m, h=0.2):
    zs = np.arange(h/2, m.extents[2], h); S = m.section_multiplane([0, 0, 0], [0, 0, 1], zs)
    for z, s in zip(zs, S):
        if s is None: yield z, None; continue
        T = s.metadata["to_3D"]; P = [Polygon(np.c_[np.asarray(p.exterior.coords), ][:, :2], [np.asarray(i.coords) for i in p.interiors]) for p in s.polygons_full]
        from shapely.affinity import affine_transform
        yield z, [affine_transform(p, [T[0, 0], T[0, 1], T[1, 0], T[1, 1], T[0, 3], T[1, 3]]) for p in P]
def pruefe(f):
    m = trimesh.load(f); m.apply_translation(-m.bounds[0]); alt = None; r = []
    for z, P in schichten(m):
        if not P: alt = None; continue
        U = unary_union([p.buffer(0) for p in P])
        if alt is not None:
            for p in P:
                a = p.buffer(0).intersection(alt).area
                if a < 0.02*p.area or a < 0.15: r.append(("INSEL", round(z, 1), round(p.area, 1), [round(v, 1) for v in p.centroid.coords[0]]))
            frei = U.difference(alt.buffer(0.3))
            for g in getattr(frei, "geoms", [frei]):
                if g.area < 3: continue
                rand = g.boundary.intersection(alt.buffer(0.35)).length                   # Anteil des Randes, der aufliegt
                tief = g.buffer(-1.25)
                if not tief.is_empty and rand < 0.45*g.boundary.length: r.append(("ueberragt", round(z, 1), round(g.area, 1), [round(v, 1) for v in g.centroid.coords[0]], f"{rand/g.boundary.length:.0%} aufliegend"))
        alt = U
    return r
if __name__ == "__main__":
    for f in sorted(glob.glob(O + "/*.stl")):
        if sys.argv[1:] and not any(a in f for a in sys.argv[1:]): continue
        r = pruefe(f); print(os.path.basename(f)[:-4], "ok" if not r else "", flush=True)
        for q in r[:8]: print("    ", *q)
