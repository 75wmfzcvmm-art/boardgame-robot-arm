"""Prueft fuer jeden Montageschritt: Einbauwege, Schrauben (Ueberschneidung, Gewindetiefe), Werkzeugzugang."""
import numpy as np, manifold3d as m3, sys, math
import montage as MO; from modell import *
import netz as N
W = {}
def welt(id):
    if id not in W:
        gl, f = FORM[id]; b = N.servo_netz(id) if id in N.SV_T else N.netz("M_" + id, f)
        if id in N.SV_T: b = b
        W[id] = b.transform(matn(FR[gl]))
    return W[id]
for k in N.SV_T: pass
def cyl(p, d, r, a, b, seg=20):
    """Zylinder entlang d ab p von a bis b"""
    T = ztrsf(p, d); return m3.Manifold.cylinder(b - a, r, r, seg).translate([0, 0, a]).transform(matn(T))
def bbo(a, b): x, y = a.bounding_box(), b.bounding_box(); return not any(x[q+3] < y[q] or y[q+3] < x[q] for q in range(3))
def vol(a, b): return (a ^ b).volume() if bbo(a, b) else 0.0
KEIN = lambda i: i not in FORM
fehler = 0
print("=== Einbauwege")
for si, s in enumerate(steps):
    da = [i for i in s.d["keep"] if not KEIN(i)]; neu = [(i, np.array(o, float), q) for i, o, q in s.d["new"] if not KEIN(i)]
    for i, off, q in neu:
        if np.linalg.norm(off) < 1: continue
        grp = {j for j, o2, q2 in neu if q2 == q and np.allclose(o2, off)}               # bewegt sich gemeinsam
        fest = da + [j for j, o2, q2 in neu if j not in grp and (q2 < q or np.linalg.norm(o2) < 1)]
        L = np.linalg.norm(off); worst = {}
        for d in [0.6, 1.5, 3, 5, 8, 12, 17, 24, 32, 42, 55, 70, 90]:
            if d > L: break
            t = welt(i).translate(off/L*d)
            for j in fest:
                v = vol(t, welt(j))
                if v > 3: worst.setdefault(j, []).append((d, round(v)))
        if worst: fehler += 1; print(f"  {si+1:2d} {s.d['t'][:34]:34s} {i:12s}", {k: v[:5] for k, v in worst.items()})
print("=== Schrauben")
for sc in schrauben:
    s = steps[sc["schritt"]]; T = mul(FR[sc["gl"]], sc["T"]) if sc["T"] else FR[sc["gl"]]; p = pt(T, sc["p"]); q = pt(T, tuple(a + b for a, b in zip(sc["p"], sc["dir"]))); d = tuple(b - a for a, b in zip(p, q)); ndir = np.array(d); P = np.array(p)
    da = [i for i in s.ids() if not KEIN(i)]; spaeter = []
    r = sc["d"]/2 if sc["typ"] != "B" else 1.1; L = sc["L"]; h = {"Z": sc["d"], "S": 0.0, "B": 1.6}[sc["typ"]]; rh = {("Z", 3): 2.75, ("Z", 2): 1.9, ("B", 2): 2.0, ("S", 3): 0, ("S", 2): 0}[(sc["typ"], sc["d"])]
    msg = []
    schaft = cyl(p, d, r*0.97, -L, -0.05 if sc["typ"] != "S" else -r*1.2)
    gew = {}
    for i in da:
        v = vol(schaft, welt(i))
        if v > 0.8: gew[i] = round(v, 1)
    kopf = None
    if h:
        kopf = cyl(p, d, rh, 0.05, h)
        for i in da:
            v = vol(kopf, welt(i))
            if v > 0.6: msg.append(f"Kopf in {i} {v:.1f}")
        auf = cyl(p, d, rh, -0.4, -0.05).volume() - math.pi*r*r*0.35; tr = sum(vol(cyl(p, d, rh, -0.4, -0.05), welt(i)) for i in da)
        if tr < 0.45*auf: msg.append(f"Kopfauflage nur {tr/auf*100:.0f}%")
    # Gewinde: Einsatzbohrung r 2,0 (M3) erkennen: frei bei r 1,93, Material bei r 2,3
    if sc["d"] == 3 and L < 20:
        eng = 0.0; u = np.cross(ndir, [1, 0, 0] if abs(ndir[0]) < .9 else [0, 1, 0]); u /= np.linalg.norm(u); w = np.cross(ndir, u); n = 0
        for t in np.arange(0.1, L, 0.2):
            c = P - ndir*t; ring = lambda rr: [c + rr*(math.cos(a)*u + math.sin(a)*w) for a in np.arange(0, 2*math.pi, math.pi/4)]
            def mat_(rr):
                k = 0
                for x in ring(rr):
                    s_ = m3.Manifold.sphere(0.06, 6).translate(x)
                    if any(vol(s_, welt(i)) > 1e-5 for i in da if "servo" not in i): k += 1
                return k
            if mat_(1.93) <= 1 and mat_(2.35) >= 6: eng += 0.2
        horn = any(i.startswith("servo") for i in gew)
        if not horn and eng < 3.6: msg.append(f"Gewinde im Einsatz nur {eng:.1f} mm")
        sc["eng"] = round(eng, 1)
    ok_teile = {"M2": ("servo",), "B": ("g_basis", "handrumpf")}
    fremd = {i: v for i, v in gew.items() if not i.startswith("servo") and not (sc["typ"] == "B" and i in ("g_basis", "handrumpf", "servo7", "servo8")) and not i.startswith("horn")}
    if fremd: msg.append(f"Schaft in {fremd}")
    # Eindringtiefe im Servo/Horn
    sv = [i for i in gew if i.startswith("servo")]
    # Werkzeug: Schluesselweite + Schaft, 70 mm frei, nur Teile die in diesem Schritt schon da sind und vor der Schraube kommen
    if sc["zugang"]:
        o_s = next(n[2] for n in s.d["new"] if n[0] == sc["id"]); vorher = [i for i in s.d["keep"] if not KEIN(i)] + [n[0] for n in s.d["new"] if n[2] <= o_s and not KEIN(n[0])]
        rt = 1.6 if sc["d"] == 3 else 1.3; wk = cyl(p, d, rt, h + 0.3, 72); kf = cyl(p, d, max(rh, 1.9)*0.98, h + 0.1, 45)
        a = {i: round(vol(wk, welt(i)), 1) for i in vorher if vol(wk, welt(i)) > 1}; b = {i: round(vol(kf, welt(i)), 1) for i in vorher if vol(kf, welt(i)) > 1}
        if a: msg.append(f"Werkzeug stoesst an {a}")
        elif b: msg.append(f"Kopf kommt nicht durch {b}")
    if msg: fehler += 1; print(f"  {sc['schritt']+1:2d} {sc['id']:5s} {sc['label'][:30]:30s} {sc['gl']:3s}", "; ".join(msg))
print("Einsatzgewinde:", sorted({(x["label"], x.get("eng")) for x in schrauben if x.get("eng")}))
print("fertig,", fehler, "Meldungen")
