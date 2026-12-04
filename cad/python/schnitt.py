import sys, cadquery as cq, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import gesamt as G, ellbogen as eb, stecker as ST
from params import *

def section_polys(shape, plane_pt, normal, axes):
    f = cq.Face.makePlane(2000, 2000, basePnt=plane_pt, dir=normal)
    try: sec = shape.intersect(f)
    except Exception: return []
    out = []
    for fc in sec.Faces():
        for w in [fc.outerWire()] + fc.innerWires():
            pts = [v.toTuple() for v in w.discretize(0.5)] if hasattr(w, "discretize") else [p.toTuple() for p in w.Vertices()]
            out.append(np.array([[p[axes[0]], p[axes[1]]] for p in pts]))
    return out

def plot(items, plane_pt, normal, axes, path, xlim, ylim, title):
    fig, ax = plt.subplots(figsize=(16, 9), dpi=110)
    cols = plt.cm.tab20(np.linspace(0, 1, len(items)))
    for (n, s), c in zip(items, cols):
        polys = section_polys(s, plane_pt, normal, axes)
        for i, p in enumerate(polys):
            ax.add_patch(Polygon(p, closed=True, fc=c, ec="k", lw=0.4, alpha=0.6))
        if polys:
            p = polys[0]; ax.text(p[:,0].mean(), p[:,1].mean(), n, fontsize=6)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal"); ax.grid(True, lw=0.3); ax.set_title(title)
    fig.savefig(path, bbox_inches="tight"); plt.close(fig)
