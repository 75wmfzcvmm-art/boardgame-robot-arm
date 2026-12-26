"""Schnelle Kollisionspruefung mit Manifold-Netzen."""
import numpy as np, manifold3d as m3, trimesh, functools, math
import gesamt as G
from arm import *
from OCP.BRepTools import BRepTools
def _servo_einfach():
    b = box(-22.7, 22.7, -12.4, 12.4, -14.4, 14.4).edges(">X and |Z").chamfer(2.9).edges("<X and |Z").fillet(1.9)
    for z0, z1 in ((14.3, 15.9), (-15.9, -14.3)):
        b = b.union(box(-22.3, 6.8, 7.0, 12.3, z0, z1)).union(box(-22.3, 6.8, -12.3, -7.0, z0, z1))
    b = b.union(box(-22.0, 3.6, -7.0, 7.0, 14.3, 17.0)).union(box(-17.4, -7.4, -9.2, 9.2, -17.7, -14.3)).union(box(-3.0, -0.2, -8.6, 8.6, -19.4, -14.3))
    c = lambda r, z0, z1: cyl_z(12.5, 0, r, z0, z1)
    return val(b.union(c(4.5, 14.3, 16.3)).union(c(10, 16.2, 18.7)).union(c(10, -17.7, -15.6)).union(c(3, -18.3, -14.3)).cut(cq.Workplane("XY").workplane(offset=17).pushPoints([(12.5 + x, y) for x, y in HORN_XY]).circle(1.25).extrude(5)))
def mani(shape, tol=0.03, ang=0.2):
    M = None
    for s in shape.Solids():
        ok = None
        for tl, an, dg in ((tol, ang, 5), (tol, ang, 4), (tol/2, ang/2, 4), (tol, ang, 3), (tol*2, ang*1.5, 3), (0.1, 0.3, 8), (0.05, 0.2, 8)):
            BRepTools.Clean_s(s.wrapped)          # altes Netz verwerfen, sonst mischt OCC grobe und feine Kanten
            v, f = s.tessellate(tl, an); V = np.array([p.toTuple() for p in v]); t = trimesh.Trimesh(V, np.array(f), process=False); t.merge_vertices(digits_vertex=dg)
            if dg < 8: t.update_faces(t.nondegenerate_faces())
            t.remove_unreferenced_vertices()
            try: x = m3.Manifold(m3.Mesh(t.vertices.astype(np.float32), t.faces.astype(np.uint32)))
            except Exception: continue
            if not x.is_empty() and abs(x.volume() - s.Volume()) < 0.03*s.Volume() + 5: ok = x; break
        if ok is None: raise RuntimeError(f"Netz nicht dicht, V={s.Volume():.0f}")
        M = ok if M is None else M + ok
    return M
def mat(t): return np.array([[t.Value(r, c) for c in range(1, 5)] for r in range(1, 4)], dtype=np.float64)
_M = {}
_SV = None
def netz(k, form):
    global _SV
    if k not in _M:
        try: _M[k] = mani(form)
        except RuntimeError as e:
            if isinstance(k, str) and k.startswith("servo"):          # Herstellermodell ist nicht dicht: vereinfachter Koerper mit denselben Aussenmassen
                _M[k] = "servo"
            else: raise RuntimeError(f"{k}: {e}")
    return _M[k]
import basis as BA, turm as TU, unterarm as UA
SV_T = {"servo1": mul(T_tr(0, 0, OLD_Z), BA.servo_trsf()), "servo2": TU.T_S2, "servo3": TU.T_S3, "servo4": UA.T_S4, "servo5": UA.T_S5, "servo6": UA.T_S6}
def servo_netz(k):
    if "sv0" not in _M: _M["sv0"] = mani(_servo_einfach())
    if k not in _M: _M[k] = _M["sv0"].transform(mat(SV_T[k]))
    return _M[k]
def items(pose, g=10.0, ohne=("anschlag_l", "anschlag_r")):
    F = {k: mat(t) for k, t in G.frames(*pose).items()}; T = G.teile(); out = {}
    for k, s in T.items():
        if k not in ohne: out[k] = (s[0], (servo_netz(k) if k in SV_T else netz(k, s[1])).transform(F[s[0]]))
    for k, s in G.beweglich_g(g).items(): out[k] = (s[0], netz((k, g), s[1]).transform(F[s[0]]))
    r = netz("ritzel_roh", G._ritz())
    for k, s in G.ritzel_pose(pose[1], pose[2]).items(): out[k] = (s[0], mani(s[1], 0.05).transform(F[s[0]]))
    return out
def kollisionen(A, nur_glieder=True, tol=1.5):
    L = [(k, g, m, m.bounding_box()) for k, (g, m) in A.items()]; res = []
    for i in range(len(L)):
        for j in range(i+1, len(L)):
            a, b = L[i], L[j]
            if nur_glieder and a[1] == b[1]: continue
            x, y = a[3], b[3]
            if any(x[q+3] < y[q] or y[q+3] < x[q] for q in range(3)): continue
            v = (a[2] ^ b[2]).volume()
            if v > G.OK.get(frozenset((a[0], b[0])), tol): res.append((a[0], b[0], round(v, 1)))
    return res
