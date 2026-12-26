import math, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import gesamt as G, kin
from params import *

def tris(shape, tol):
    v, f = shape.tessellate(tol, 0.5)
    v = np.array([(p.x, p.y, p.z) for p in v]); return v[np.array(f)]

def render(items, path, elev, azim, title, size=(12,9), tol=0.5, zoom=1.0):
    fig = plt.figure(figsize=size, dpi=150); ax = fig.add_subplot(111, projection="3d")
    L = np.array([0.3, -0.5, 0.85]); L /= np.linalg.norm(L)
    T_all, C_all = [], []
    for name, shape, color in items:
        T = tris(shape, tol if not name.startswith(("fig","felder","brett")) else 1.5)
        n = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); n /= (np.linalg.norm(n,axis=1)[:,None]+1e-12)
        sh = 0.42 + 0.58*np.abs(n @ L)
        c = np.array(matplotlib.colors.to_rgb(color))
        T_all.append(T); C_all.append(np.clip(c[None,:]*sh[:,None], 0, 1))
    T = np.vstack(T_all); C = np.vstack(C_all)
    ax.add_collection3d(Poly3DCollection(T, facecolors=C, edgecolor="none"))
    A = T.reshape(-1,3); mn, mx = A.min(0), A.max(0); c = (mn+mx)/2; r = (mx-mn).max()/2/zoom
    ax.set_xlim(c[0]-r, c[0]+r); ax.set_ylim(c[1]-r, c[1]+r); ax.set_zlim(c[2]-r, c[2]+r)
    ax.set_box_aspect((1,1,1)); ax.view_init(elev, azim); ax.set_axis_off()
    ax.set_title(title, fontsize=14)
    plt.tight_layout(); fig.savefig(path, bbox_inches="tight", facecolor="white"); plt.close(fig)

# Industrie-Farbgebung: tragende Teile weiss/hellgrau, Gelenke grau, Greifer anthrazit
COL = dict(G.COL)
for k in ("wange_r","wange_l","nabe","ua_l","ua_r","ua_v","hand","zinke","haube","deckel_r","deckel_l","abdeckung_v","oa_l","oa_r",
          "kopf_l","kopf_r","uah_l","uah_r","abd_l","abd_r"):
    COL[k] = "#eceef0"
for k in ("servohalter","servohalter2","ua_v"): COL[k] = "#c9cdd2"
COL.update({"finger_o":"#e07a1f","finger_u":"#e07a1f","grundplatte":"#c9cdd2","scheibe40":"#8a8f96","scheibe40_2":"#8a8f96",
            "rohr1":"#b8bcc2","lager":"#9aa0a6"})

def arm(p):
    return [(n, s, COL.get(n, "#3a3a3a")) for n, s in G.assemble(*p)]

if __name__ == "__main__":
    import sys
    pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
    env = G.umgebung()
    tgt = kin.target(4, 3, carry)
    p = G.pose_from_target(*tgt)
    pawn = G.figur("p", tgt[0], tgt[1], tgt[2] - pick)
    figs = G.figuren(skip={(4,1)}) + [("fig_g", pawn, "#f2efe6")]
    render(env + figs + arm(p), "out/gesamt_senkrecht.png", 22, -135, "Version 3 – Greifen von oben: Bauer e2 wird nach e4 getragen")
    tgt = kin.target(4, 5, pick)
    p = G.pose_from_target(*tgt, modus="waagrecht")
    q = G.figur("q", tgt[0], tgt[1], BOARD_Z)
    figs = [f for f in G.figuren() if f[0][-1] in "07" and f[0] != "fig_47"] + [("fig_q", q, "#262626")]
    render(env + figs + arm(p), "out/gesamt_waagrecht.png", 14, -120, "Version 3 – Greifen von der Seite: Figur auf e6")
    p = (0.0, math.radians(40), math.radians(-95), math.radians(25), math.radians(-30), math.radians(20))
    keep = ("ua_l","ua_r","servo_unterarm","lager","ua_v","servo_nicken","stift","hand","zinke","lager_nick","lager_roll","rollflansch","servo_rollen","g_basis","g_fuehrung","ritzel","zst_o","zst_u","finger_o","finger_u","servo_greifer")
    items = [(n, s, c) for n, s, c in arm(p) if n in keep]
    render(items, "out/hand_nah.png", 20, -50, "Unterarm-Drehachse, Handgelenk und Greifer (Unterarmhaube ausgeblendet)")
    p = (0.0, math.radians(60), math.radians(-60), 0.0, 0.0, 0.0)
    items = [(n, s, c) for n, s, c in arm(p) if n in ("grundplatte","wange_r","wange_l","servohalter","servohalter2","scheibe40",
             "scheibe40_2","servo_schulter","servo_schulter2","nabe","welle")]
    render(items, "out/schulter_doppel.png", 25, -60, "Schulter mit zwei Servos auf einem Riemen (Hauben ausgeblendet)")
    p = (0.0, math.radians(60), math.radians(-60), 0.0, 0.0, 0.0)
    items = [(n, s, c) for n, s, c in arm(p) if n not in ("kopf_r","abd_r","oa_r","uah_r") and n not in [k for k in G.parts()][:0]]
    items = [(n, s, c) for n, s, c in items if n in ("kopf_l","abd_l","servo_ellbogen","servo_ellbogen2","scheibe_ea","scheibe_eb","riemen_a","riemen_b",
             "lager_el","lager_er","welle_e","ua_l","ua_r","servo_unterarm","lager","ua_v","oa_l")]
    render(items, "out/ellbogen_doppel.png", 15, 60, "Ellbogen: Welle in 2x 608, zwei Riemen 40:60 (rechte Haelften ausgeblendet)")

    import greifer2 as g2, sts3032 as S, hand3 as h3, cadquery as cq
    c = "#4a4f57"
    zo = g2.zahnstange(g2.G_POSE).val(); fo = g2.finger(g2.G_POSE).val()
    it = [("basis", g2.greifer_basis().val(), "#c9cdd2"), ("fuehrung", g2.greifer_fuehrung().val(), "#eceef0"), ("ritzel", g2.ritzel_gestellt(), c),
          ("zo", zo, c), ("zu", g2.unten(zo), c), ("fo", fo, "#e07a1f"), ("fu", g2.unten(fo), "#e07a1f"), ("flansch", h3.rollflansch().val(), c),
          ("servo", S.solid().moved(cq.Location(g2.greifer_servo_trsf())), "#222222")]
    render(it, "out/greifer_iso.png", 28, -55, "Zahnstangengreifer: Gehaeuse, Ritzel m1 z24, Fin-Ray-Finger (TPU)")
    render(it, "out/greifer_oben.png", 89, -90, "Draufsicht: Fin-Ray-Finger, Oeffnung 20 mm (6-40 mm moeglich)")
    render([x for x in it if x[0] != "fuehrung"], "out/greifer_innen.png", 35, -125, "Ohne Fuehrungsgehaeuse: Ritzel treibt beide Zahnstangen gegenlaeufig")
