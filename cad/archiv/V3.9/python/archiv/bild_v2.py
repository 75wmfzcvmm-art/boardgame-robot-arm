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
for k in ("wange_r","wange_l","nabe","u_h","u_i","n_h","n_i","halter_e","halter_w","haube","deckel_r","deckel_l",
          "oa_l","oa_r","ua_l","ua_r"):
    COL[k] = "#eceef0"
for k in ("halter_e","halter_w","servohalter"): COL[k] = "#c9cdd2"
COL.update({"gkoerper":"#4a4f57","backe":"#e07a1f","grundplatte":"#c9cdd2","scheibe40":"#8a8f96","rohr1":"#b8bcc2","rohr2":"#b8bcc2"})

def arm(p):
    return [(n, s, COL.get(n, "#3a3a3a")) for n, s in G.assemble(*p)]

if __name__ == "__main__":
    pick = 0.5*0.53*KING_H; carry = KING_H + 15 + 0.5*KING_H
    env = G.umgebung()
    # 1) senkrecht: Bauer e2 -> e4
    tgt = kin.target(4, 3, carry)
    p = G.pose_from_target(*tgt)
    pawn = G.figur("p", tgt[0], tgt[1], tgt[2] - pick)
    figs = G.figuren(skip={(4,1)}) + [("fig_g", pawn, "#f2efe6")]
    render(env + figs + arm(p), "out/gesamt_senkrecht.png", 22, -135, "Greifen von oben: Bauer e2 wird nach e4 getragen")
    # 2) waagrecht: Dame auf e6 von vorne (Feld davor frei)
    tgt = kin.target(4, 5, 0.5*KING_H*0.9*0.5)
    p = G.pose_from_target(*tgt, modus="waagrecht")
    q = G.figur("q", tgt[0], tgt[1], BOARD_Z)
    figs = [f for f in G.figuren() if f[0][-1] in "07" and f[0] != "fig_37"] + [("fig_q", q, "#262626")]
    render(env + figs + arm(p), "out/gesamt_waagrecht.png", 14, -120, "Greifen von der Seite: Figur auf e6, Greifer waagrecht")
    # 3) Hand nah
    p = (0.0, math.radians(35), math.radians(-90), math.radians(-35), math.radians(30))
    items = [(n, s, c) for n, s, c in arm(p) if n in ("halter_w","servo_nicken","n_h","n_i","servo_rollen","gkoerper","backe","servo_greifer","rohr2","ua_l","ua_r","u_h","u_i")]
    render(items, "out/hand_nah.png", 20, -50, "Hand: Nicken, Rollen, Greifer (Rollachse 30 Grad gedreht)")
