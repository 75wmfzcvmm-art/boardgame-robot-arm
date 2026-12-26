import sys, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import druckcheck as DC
def bild(stl, d, path, views=((25,-60),(-25,-60))):
    m = trimesh.load(stl, force="mesh"); m.merge_vertices()
    m.apply_transform(DC.rot_down(DC.DIRS[d]))
    n = m.face_normals; z0 = m.bounds[0][2]
    fz = m.vertices[m.faces][:, :, 2]
    bed = (n[:, 2] < -0.99) & (fz.max(axis=1) < z0 + 0.05)
    oh = (n[:, 2] < -DC.COS45) & ~bed
    T = m.vertices[m.faces]
    L = np.array([0.3,-0.5,0.85]); L/=np.linalg.norm(L)
    sh = 0.45+0.55*np.abs(n@L)
    C = np.where(oh[:,None], np.array([0.85,0.1,0.1]), np.array([0.8,0.82,0.85]))*sh[:,None]
    C[bed] = np.array([0.2,0.5,0.9])*sh[bed][:,None]
    fig = plt.figure(figsize=(14,6), dpi=110)
    for i,(el,az) in enumerate(views):
        ax = fig.add_subplot(1,len(views),i+1, projection="3d")
        ax.add_collection3d(Poly3DCollection(T, facecolors=np.clip(C,0,1), edgecolor="none"))
        mn, mx = m.bounds; c=(mn+mx)/2; r=(mx-mn).max()/2
        ax.set_xlim(c[0]-r,c[0]+r); ax.set_ylim(c[1]-r,c[1]+r); ax.set_zlim(c[2]-r,c[2]+r); ax.set_box_aspect((1,1,1))
        ax.view_init(el, az); ax.set_axis_off()
    fig.suptitle(f"{stl.split('/')[-1]}  Lage {d} nach unten  (rot: Ueberhang >45°, blau: Bett)")
    fig.savefig(path, bbox_inches="tight"); plt.close(fig)
if __name__ == "__main__":
    bild(sys.argv[1], sys.argv[2], sys.argv[3])
