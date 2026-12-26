import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

def tris(shape, tol=0.3):
    v, f = shape.tessellate(tol, 0.3)
    v = np.array([(p.x, p.y, p.z) for p in v]); return v[np.array(f)]

def render(items, path, elev=22, azim=-58, title=None, size=(9,7)):
    fig = plt.figure(figsize=size, dpi=130); ax = fig.add_subplot(111, projection="3d")
    L = np.array([0.4, -0.6, 0.8]); L /= np.linalg.norm(L)
    allv = []; ALLT=[]; ALLC=[]
    for shape, color, alpha in items:
        T = tris(shape); allv.append(T.reshape(-1,3))
        n = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); n /= (np.linalg.norm(n,axis=1)[:,None]+1e-12)
        sh = 0.35 + 0.65*np.abs(n @ L)
        c = np.array(matplotlib.colors.to_rgb(color))
        fc = np.clip(c[None,:]*sh[:,None], 0, 1)
        ALLT.append(T); ALLC.append(np.c_[fc, np.full(len(fc), alpha)])
    pc = Poly3DCollection(np.vstack(ALLT), facecolors=np.vstack(ALLC), edgecolor='none')
    ax.add_collection3d(pc)
    A = np.vstack(allv); mn, mx = A.min(0), A.max(0); c = (mn+mx)/2; r = (mx-mn).max()/2
    ax.set_xlim(c[0]-r, c[0]+r); ax.set_ylim(c[1]-r, c[1]+r); ax.set_zlim(c[2]-r, c[2]+r)
    ax.set_box_aspect((1,1,1)); ax.view_init(elev, azim); ax.set_axis_off()
    if title: ax.set_title(title, fontsize=12)
    plt.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)
