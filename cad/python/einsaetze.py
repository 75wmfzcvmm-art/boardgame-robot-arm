"""Zaehlt M3-Gewindeeinsaetze (Bohrung D 4,0) je Druckteil aus der Geometrie."""
import druck as D
from arm import *
from OCP.BRepAdaptor import BRepAdaptor_Surface
def zaehle(s):
    G = []
    for f in val(s).Faces():
        if f.geomType() != "CYLINDER": continue
        a = BRepAdaptor_Surface(f.wrapped); c = a.Cylinder()
        if abs(c.Radius() - INSERT_HOLE/2) > 0.01: continue
        o, d = c.Axis().Location(), c.Axis().Direction(); O, R = np.array([o.X(), o.Y(), o.Z()]), np.array([d.X(), d.Y(), d.Z()])
        u = (a.FirstUParameter() + a.LastUParameter())/2; v = (a.FirstVParameter() + a.LastVParameter())/2; p = a.Value(u, v); P = np.array([p.X(), p.Y(), p.Z()])
        n = f.normalAt(cq.Vector(*P)); r = P - O; r = r - R*(r@R)
        if np.dot(r, n.toTuple()) > 0: continue                    # aussen gewoelbt
        fuss = O - R*(O@R); t = P@R; G.append((R if R[np.argmax(abs(R))] > 0 else -R, fuss, P, a.LastUParameter() - a.FirstUParameter(), a.LastVParameter() - a.FirstVParameter()))
    out = []
    for R, F, P, w, h in G:
        for q in out:
            if np.linalg.norm(q[0] - R) < .01 and np.linalg.norm(q[1] - F) < .05 and abs((q[2] - P)@R) < 4: q[3] += w; q[4] = max(q[4], h); break
        else: out.append([R, F, P, w, h])
    return [q for q in out if q[3] > 4.5]
if __name__ == "__main__":
    n = 0
    for d, f, a, *_ in D.liste():
        x = zaehle(f)
        if x: print(f"{d:28s} {len(x)} x {a}  Tiefe {sorted({round(q[4], 1) for q in x})}"); n += len(x)*a
    print("gesamt", n)
