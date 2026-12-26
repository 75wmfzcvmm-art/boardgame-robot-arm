"""Gemeinsame Grundlage der Anleitungen: Geometrien (geos), Teile (items) und Schritte (St). Haltung im Bild: POSE."""
import json, math, base64, numpy as np, cadquery as cq
import gesamt as G, raeder as RD, turm as TU, oberarm as OA, unterarm as UA, hand4 as H4, hand3 as H3, greifer2 as G2, kamera as KA, sts3032 as S3, basis as BA
from arm import *
POSE = (0.0, math.radians(60), math.radians(-60), 0.0, 0.0, 0.0)
def frames_at(pose=POSE): return G.frames(*pose)
FR = frames_at()
def matn(t): return np.array([[t.Value(r, c) for c in range(1, 5)] for r in range(1, 4)])
geos, items, steps, schrauben = {}, {}, [], []
def geo(key, shape, tol=0.12, ang=0.35):
    if key in geos: return key
    V, F, n = [], [], 0
    for f in val(shape).Faces():
        try: v, t = f.tessellate(tol, ang)
        except Exception: continue
        V += [p.toTuple() for p in v]; F += [(a+n, b+n, c+n) for a, b, c in t]; n += len(v)
    V = np.array(V, float); lo, hi = V.min(0), V.max(0); sc = np.maximum(hi - lo, 1e-6)
    q = np.round((V - lo)/sc*65535).astype("<u2"); F = np.array(F).ravel(); ix = F.astype("<u2") if n < 65536 else F.astype("<u4")
    geos[key] = dict(lo=lo.round(4).tolist(), sc=sc.round(4).tolist(), v=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(ix.tobytes()).decode(), w=2 if n < 65536 else 4)
    return key
KIND = {"druck": "druck", "servo": "servo", "lager": "metall", "elektronik": "elektronik"}
FORM = {}                                   # id -> (glied, OCC-Form im Gliedrahmen)
def item(id, g, T, kind="druck", name=None): items[id] = dict(g=g, m=matn(T).round(5).ravel().tolist(), k=kind, n=name or id, s=0); return id
def laden():
    for k, (gl, form, art, name) in G.alle(POSE).items():
        if art == "servo" and "3215" in name: item(k, geo("sts3215", servo_solid(), 0.25, 0.6), mul(FR[gl], SV_T[k]), "servo", name)
        else: item(k, geo(k, form, *((0.2, 0.5) if k in ("rad_s", "rad_e", "ritzel2", "ritzel3", "ritzel4") else (0.12, 0.35))), FR[gl], KIND[art], name)
        FORM[k] = (gl, form)
    # STS3032 mit getrenntem Horn
    s = S3.solid(); big = cq.Workplane("XY").workplane(offset=S3.BOSS_Z1).rect(80, 80).extrude(20).val(); koe, horn = s.cut(big), s.intersect(big)
    for k, h, gl, t in (("servo7", "horn7", "L3", H3.roll_trsf()), ("servo8", "horn8", "L4", G2.greifer_servo_trsf())):
        n = items[k]["n"]; item(k, geo("sts3032", koe), mul(FR[gl], t), "servo", n); item(h, geo("horn3032", horn), mul(FR[gl], t), "metall", "Rundhorn STS3032"); FORM[k] = (gl, place(koe, t)); FORM[h] = (gl, place(horn, t))
    b = G.brett(); T0 = gp_Trsf()
    item("brett", geo("brett", cq.Compound.makeCompound([b[0][0], b[2][0]]), 0.3, 0.5), T0, "brett", "Schachbrett"); item("brett2", geo("brett2", b[1][0], 0.3, 0.5), T0, "brett2", "Schachbrett, dunkle Felder")
import netz as _N
SV_T = _N.SV_T
# ---------- Schrauben: Kopfauflage z = 0, Kopf +z, Schaft -z
def zyl(d, z0, z1): return cq.Workplane("XY").workplane(offset=z0).circle(d/2).extrude(z1 - z0)
def schraube(typ, d, L):
    k = f"{typ}{d}x{L}"
    if k in geos: return k
    if typ == "Z": s = zyl({3: 5.5, 2: 3.8}[d], 0, d).cut(cq.Workplane("XY").workplane(offset=d*0.5).polygon(6, d*0.95).extrude(d)).union(zyl(d, -L, 0.1))
    if typ == "S": s = zyl(d, -L, -0.1).union(cq.Workplane("XY").circle(d).workplane(offset=-d*0.55).circle(d/2).loft()).cut(cq.Workplane("XY").workplane(offset=-d*0.35).polygon(6, d*0.75).extrude(d))
    if typ == "B": s = zyl(4.0, 0, 1.6).union(zyl(2.2, -L, 0.1))
    if typ == "M": s = cq.Workplane("XY").polygon(6, 6.35).circle(1.5).extrude(2.4)
    return geo(k, s, 0.08, 0.5)
def ztrsf(p, d): return cq.Plane(origin=tuple(p), normal=tuple(d)).location.wrapped.Transformation()
KLAR = {"Z": "Zylinderschraube", "S": "Senkschraube", "B": "Blechschraube"}
class St:
    """Ein Montageschritt. add(id, weg, reihenfolge): Teil kommt aus Richtung `weg` (im Gliedrahmen) an seinen Platz."""
    def __init__(s, sec, t, txt, view, keep=(), warn=None, focus=None):
        s.d = dict(sec=sec, t=t, txt=txt, view=view, keep=list(keep), new=[], bom=[], warn=warn, focus=focus); s.rec = []; steps.append(s)
    def add(s, id, off=(0, 0, 0), o=0, gl=None):
        gl = gl or FORM[id][0] if id in FORM else gl or "W"; M = matn(FR[gl])[:, :3]
        s.d["new"].append([id, (M @ np.array(off, float)).round(3).tolist(), o]); return s
    def scr(s, typ, d, L, pts, dirn, gl, T=None, dist=45, o=5, label=None, zugang=True):
        g = schraube(typ, d, L); T0 = mul(FR[gl], T) if T else FR[gl]; label = label or f"{KLAR[typ]} {'ST2,2' if typ == 'B' else 'M%d' % d}×{str(L).replace('.', ',')}"
        for p in pts:
            id = f"s{len(schrauben)+1}"; item(id, g, mul(T0, ztrsf(p, dirn)), "schraube", label); items[id]["s"] = 1
            schrauben.append(dict(id=id, typ=typ, d=d, L=L, gl=gl, T=T, p=tuple(p), dir=tuple(dirn), schritt=len(steps) - 1, zugang=zugang, label=label))
            M = matn(T0)[:, :3]; s.d["new"].append([id, (M @ (np.array(dirn, float)*dist)).round(3).tolist(), o])
        return s.b(len(pts), label)
    def b(s, n, label):
        for q in s.d["bom"]:
            if q[1] == label: q[0] += n; return s
        s.d["bom"].append([n, label]); return s
    def ids(s): return s.d["keep"] + [n[0] for n in s.d["new"]]
def schreiben(pfad, **extra):
    use = {x for s in steps for x in s.ids()}; it = {k: v for k, v in items.items() if k in use}; ge = {k: v for k, v in geos.items() if k in {i["g"] for i in it.values()}}
    json.dump(dict(geos=ge, items=it, steps=[s.d for s in steps], **extra), open(pfad, "w"), ensure_ascii=False, separators=(",", ":")); return len(it), len(steps)
