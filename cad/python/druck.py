"""Drucklagen, Export (STL in Drucklage, STEP in Einbaulage) und Druckpruefung: Ueberhang, Bruecken, Wandstaerke, Bettauflage."""
import sys, os, json, numpy as np, trimesh, gesamt as G, netz as N, raeder as RD, oberarm as OA, hand4 as H4, basis as BA, turm as TU, greifer2 as G2, kamera as KA, hand3 as H3
from arm import *
AUS = "/home/claude/work/v4/out"
# (Datei, Form, Anzahl, Bettseite, Material, Farbe, neu?)
def liste():
    T = {k: v[1] for k, v in G.teile().items()}
    r = lambda sp, n: val(RD.ritzel(sp, n))
    L = [("T0-1_Basisgehaeuse", T["basis"], 1, "+Z", "PETG", "dunkel", "alt"), ("T0-2_Bodendeckel", T["basis_deckel"], 1, "-Z", "PETG", "dunkel", "neu"),
     ("T0-4_Brettanschlag_links", T["anschlag_l"], 1, "-Z", "PETG", "dunkel", "alt"), ("T0-4_Brettanschlag_rechts", T["anschlag_r"], 1, "-Z", "PETG", "dunkel", "alt"), ("T0-5_Treiberplatte", T["treiberplatte"], 1, "-Z", "PETG", "dunkel", "neu"),
     ("T0-6_Lagerturm", T["lagerturm"], 1, "-Z", "PETG", "dunkel", "neu"),
     ("T1-1_Drehscheibe", T["drehscheibe"], 1, "+Z", "PETG", "grau", "neu"), ("T1-2_Turm_links", T["turm_l"], 1, "-Y", "PETG", "weiss", "neu"), ("T1-3_Turm_rechts", T["turm_r"], 1, "+Y", "PETG", "weiss", "neu"),
     ("T1-4_Radschutz_Schulter", T["turm_schutz"], 1, "+Y", "PETG", "weiss", "neu"), ("T1-5_Kappe", val(TU.kappe()), 2, "+Y", "PETG", "orange", "neu"), ("T1-6_Armauflage", T["armauflage"], 1, "+Y", "PETG", "weiss", "neu"),
     ("T2-1_Schulterrad_54Z", T["rad_s"], 1, "-Y", "PETG", "grau", "neu"), ("T2-2_Ellbogenrad_36Z", val(RD.rad_mit_zapfen(Z_E, G.WF_E)), 1, "-Y", "PETG", "grau", "neu"),
     ("T2-3a_Ritzel_18Z_normal", r(BACKLASH/2, 1), 3, "+Z", "PETG", "orange", "neu"), ("T2-3b_Ritzel_18Z_stramm", r(BACKLASH/2 - 0.08, 2), 3, "+Z", "PETG", "orange", "neu"), ("T2-3c_Ritzel_18Z_locker", r(BACKLASH/2 + 0.10, 3), 3, "+Z", "PETG", "orange", "neu"),
     ("T2-4_Haltescheibe", val(RD.haltescheibe()), 2, "+Y", "PETG", "grau", "neu"), ("T2-5_Oberarmhaelfte", T["arm_u"], 2, "+Y", "PETG", "weiss", "neu"), ("T2-6_Verbinder", val(OA.verbinder()), 1, "-X", "PETG", "grau", "neu"), ("T2-7_Armkappe", val(OA.kappe_arm()), 2, "-Y", "PETG", "orange", "neu"),
     ("T3-1_Ellbogen_links", T["ell_l"], 1, "-Y", "PETG", "weiss", "neu"), ("T3-2_Ellbogen_rechts", T["ell_r"], 1, "+Y", "PETG", "weiss", "neu"), ("T3-3_Drehgehaeuse", T["drehg"], 1, "+X", "PETG", "weiss", "neu"),
     ("T3-4_Drehzapfen", T["zapfen"], 1, "+X", "PETG", "grau", "neu"), ("T3-5_Unterarm_vorne", T["ua_v"], 1, "-X", "PETG", "weiss", "neu"), ("T3-6_Kabeldeckel", T["deckel"], 1, "+Y", "PETG", "weiss", "neu"), ("T3-7_Radschutz_Ellbogen", T["ell_schutz"], 1, "+Y", "PETG", "weiss", "neu"),
     ("T4-1_Handrumpf", T["handrumpf"], 1, "-X", "PETG", "weiss", "neu"), ("T4-2_Handwinkel", T["handwinkel"], 1, "-Y", "PETG", "weiss", "neu"),
     ("T4-3_Greifer-Basis", T["g_basis"], 1, "-X", "PETG", "dunkel", "neu"), ("T4-4_Fuehrungsgehaeuse", T["g_fuehrung"], 1, "-Z", "PETG", "dunkel", "neu"), ("T4-5_Rollflansch", T["rollflansch"], 1, "-X", "PETG", "grau", "alt"),
     ("T4-6_Greiferritzel", val(G2.ritzel()), 1, "-X", "PETG", "dunkel", "neu"), ("T4-7_Zahnstange", val(G2.zahnstange()), 2, "+Z", "PETG", "dunkel", "neu"), ("T4-8_Finger_TPU95A", val(G2.finger()), 2, "-Z", "TPU 95A", "orange", "alt"), ("T4-9_Kamerahalter", val(KA.kamera_halter()), 1, "-Z", "PETG", "weiss", "neu")]
    return L
DIR = {"-Z": (0,0,-1), "+Z": (0,0,1), "-X": (-1,0,0), "+X": (1,0,0), "-Y": (0,-1,0), "+Y": (0,1,0)}
def netz_druck(form, bett, tol=0.02, ang=0.15):
    for dg, tl in ((5, tol), (4, tol), (4, tol/2), (3, tol), (3, tol*2)):
        v, f = form.tessellate(tl, ang); t = trimesh.Trimesh(np.array([p.toTuple() for p in v]), np.array(f), process=False); t.merge_vertices(digits_vertex=dg); t.update_faces(t.nondegenerate_faces()); t.remove_unreferenced_vertices()
        if t.is_watertight: break
    t.apply_transform(trimesh.geometry.align_vectors(np.array(DIR[bett], float), [0, 0, -1.0])); t.apply_translation(-np.array([*t.bounds.mean(0)[:2], t.bounds[0][2]]))
    return t
def pruefe(t, grenz=2.15):
    n, A, C = t.face_normals, t.area_faces, t.triangles; z = C[:, :, 2]
    bett = (n[:, 2] < -0.99) & (z.max(1) < 0.05); out = {"bett": A[bett].sum()}
    # Ueberhang > 50 Grad, zusammenhaengend; Bruecken: Spannweite ueber freien Raum
    oh = (n[:, 2] < -np.cos(np.radians(43))) & ~bett & (z.min(1) > 0.3)
    adj = t.face_adjacency; m = oh[adj[:, 0]] & oh[adj[:, 1]]; g = trimesh.graph.connected_components(adj[m], nodes=np.where(oh)[0], min_len=1); L = []
    for c in g:
        c = np.asarray(c); a = A[c].sum()
        if a < 12: continue
        p = t.vertices[np.unique(t.faces[c])]; e = p.max(0) - p.min(0); flach = (n[c][:, 2] < -0.985).mean(); L.append((round(a), round(e[0], 1), round(e[1], 1), round(p[:, 2].min(), 1), "Bruecke" if flach > .8 else "schraeg", np.round(p.mean(0)[:2], 0).tolist()))
    out["ueberhang"] = sorted(L, key=lambda q: -q[0])
    # Wandstaerke: Strahl von der Flaeche nach innen
    np.random.seed(1); P, fi = trimesh.sample.sample_surface_even(t, 9000); nn = n[fi]; o = P - nn*0.01
    loc, ri, tri = t.ray.intersects_location(o, -nn, multiple_hits=False); d = np.full(len(P), np.inf); d[ri] = np.linalg.norm(loc - o[ri], axis=1)
    par = np.zeros(len(P), bool); par[ri] = (n[tri] * nn[ri]).sum(1) < -0.9          # nur echte Waende (gegenueberliegende Flaeche parallel)
    w = (d < grenz) & par; dd = P[w]; out["duenn"] = []
    if w.sum() >= 3:
        lab = np.zeros(len(dd), int); k = 0
        from scipy.spatial import cKDTree
        tr = cKDTree(dd); un = set(range(len(dd)))
        while un:
            s = [un.pop()]; gr = [s[0]]
            while s:
                for q in tr.query_ball_point(dd[s.pop()], 5.0):
                    if q in un: un.remove(q); s.append(q); gr.append(q)
            if len(gr) >= 3: out["duenn"].append((round(float(d[w][gr].min()), 2), round(float(np.median(d[w][gr])), 2), len(gr), np.round(dd[gr].mean(0), 1).tolist()))
        out["duenn"].sort()
    return out
if __name__ == "__main__":
    os.makedirs(AUS + "/STL", exist_ok=True); os.makedirs(AUS + "/STEP", exist_ok=True); nur = sys.argv[1:]
    J = {}
    for d, f, n, b, mat, col, neu in liste():
        if nur and not any(d.startswith(x) for x in nur): continue
        t = netz_druck(f, b); e = t.extents; r = pruefe(t); J[d] = dict(anzahl=n, bett=b, material=mat, farbe=col, stand=neu, masse_voll=round(t.volume*1.27e-3, 1), groesse=[round(float(x), 1) for x in e])
        t.export(f"{AUS}/STL/{d}{'_%dx' % n if n > 1 else ''}.stl"); cq.exporters.export(cq.Workplane(obj=f), f"{AUS}/STEP/{d}.step")
        print(f"{d:28s} dicht {t.is_watertight} {e.round(0).tolist()} V {t.volume/1000:.1f} Bett {r['bett']:.0f} mm2", "" if max(e) <= 250 else "!!! ZU GROSS")
        if True:
            for q in r["ueberhang"][:5]: print("     Ueberhang", q)
            for q in r["duenn"][:12]: print("     duenn", q)
        sys.stdout.flush()
    if not nur: json.dump(J, open(AUS + "/teile.json", "w"), indent=1)
