"""Teil 6: Verkleidungsschalen fuer Ober- und Unterarm (Industrie-Optik).
Zwei Halbschalen je Glied (Trennung bei Y = 0), innen Rippen, die das Rohr klemmen."""
import cadquery as cq
from params import *
from arm import box, holes_y, FORE_SOCKET

Y0, Y1, ZH, R, WALL = -18.4, 18.4, 18.8, 8.0, 1.2      # V3.2 symmetrisch

def _profil(x0, x1, inset=0.0):
    w = (Y1 - Y0) - 2*inset; h = 2*(ZH - inset)
    return (cq.Workplane("YZ").workplane(offset=x0).center((Y0 + Y1)/2, 0)
            .rect(w, h).extrude(x1 - x0).edges("|X").fillet(R - inset))

def schale(x0, x1, rippen, seite):
    """seite -1: Halbschale Y<0 (Schraubenkopfseite), +1: Y>0 (Gewindeeinsaetze)."""
    s = _profil(x0, x1).cut(_profil(x0 - 1, x1 + 1, WALL))
    for xr in rippen:
        s = s.union(_profil(xr - 3, xr + 3).cut(box(xr - 4, xr + 4, -TUBE_FIT/2, TUBE_FIT/2, -TUBE_FIT/2, TUBE_FIT/2)))
    half = box(x0 - 1, x1 + 1, Y0 - 1, 0, -ZH - 1, ZH + 1) if seite < 0 else box(x0 - 1, x1 + 1, 0, Y1 + 1, -ZH - 1, ZH + 1)
    s = s.intersect(half)
    pts = [(xr, z) for xr in rippen for z in (12.5, -12.5)]
    if seite < 0:
        s = s.cut(holes_y(pts, M3_CLEAR, Y0 - 1, 0.1)).cut(holes_y(pts, M3_HEAD_D, Y0 - 1, -10.0))   # M3x16
    else:
        s = s.cut(holes_y(pts, INSERT_HOLE, -0.1, INSERT_DEPTH))
    return s

OA_X = (40.0, L1 - 175.0); OA_R = (70.0, 125.0)          # V3.2: endet am Ellbogenkopf
UA_X = (FORE_SOCKET[0], L2 - 84.0); UA_R = (160.0,)

def oberarm_schale(seite):  return schale(*OA_X, OA_R, seite)
def unterarm_schale(seite): return schale(*UA_X, UA_R, seite)
