"""Teil 6: Oberarm-Traegerschalen (V3.2c: tragend, ersetzen das Alurohr).
Zwei Halbschalen (Trennung bei Y = 0), verklebt und an den Rippen verschraubt, an Nabe und Ellbogenkopf seitlich angeschraubt."""
import cadquery as cq
from params import *
from arm import box, holes_y, FORE_SOCKET

Y0, Y1, ZH, R, WALL = -18.4, 18.4, 18.8, 8.0, 1.2      # V3.2 symmetrisch

def _profil(x0, x1, inset=0.0):
    w = (Y1 - Y0) - 2*inset; h = 2*(ZH - inset)
    return (cq.Workplane("YZ").workplane(offset=x0).center((Y0 + Y1)/2, 0)
            .rect(w, h).extrude(x1 - x0).edges("|X").fillet(R - inset))

def schale(x0, x1, rippen, seite, wall=WALL, anschluss=()):
    """seite -1: Halbschale Y<0 (Schraubenkopfseite), +1: Y>0 (Gewindeeinsaetze).
    anschluss: X-Stellen, an denen die Schale mit M3x8 seitlich an einen Aufnahmeblock (Y +-12,5) geschraubt wird."""
    s = _profil(x0, x1).cut(_profil(x0 - 1, x1 + 1, wall))
    for xr in rippen:
        s = s.union(_profil(xr - 5, xr + 5).cut(box(xr - 6, xr + 6, -TUBE_FIT/2, TUBE_FIT/2, -TUBE_FIT/2, TUBE_FIT/2)))   # V3.7b: 10 statt 6 mm
    half = box(x0 - 1, x1 + 1, Y0 - 1, 0, -ZH - 1, ZH + 1) if seite < 0 else box(x0 - 1, x1 + 1, 0, Y1 + 1, -ZH - 1, ZH + 1)
    for xa in anschluss:                                   # Auflagen an den Aufnahmebloecken + M3x8
        for sg in (-1, 1):
            pad = box(xa - 6, xa + 6, *sorted((sg*12.6, sg*(Y1 - 0.5))), -11, 11)
            s = s.union(pad.intersect(_profil(x0, x1)))
            ap = [(xa, z) for z in (7.0, -7.0)]
            a, b = sorted((sg*12.5, sg*(Y1 + 1)))
            s = s.cut(holes_y(ap, M3_CLEAR, a, b))
            a, b = sorted((sg*(Y1 - M3_HEAD_CB), sg*(Y1 + 1)))
            s = s.cut(holes_y(ap, M3_HEAD_D, a, b))
    s = s.intersect(half)
    pts = [(xr, z) for xr in rippen for z in (11.5, -11.5)]   # V3.7b: 12,5 -> 11,5, die Kopfsenkung lief in die Innenrundung
    if seite < 0:
        s = s.cut(holes_y(pts, M3_CLEAR, Y0 - 1, 0.1)).cut(holes_y(pts, M3_HEAD_D, Y0 - 1, -10.0))   # M3x16
    else:
        s = s.cut(holes_y(pts, INSERT_HOLE, -0.1, INSERT_DEPTH))
    return s

OA_X = (40.0, L1 - 175.0); OA_R = (70.0, 100.0, 125.0)   # V3.2: endet am Ellbogenkopf
OA_WALL = 2.4                                              # V3.2c: tragende Schale (ersetzt das Alurohr)
OA_ANSCHLUSS = (50.0, L1 - 183.0)                          # Schrauben in Nabe (X 50) und Ellbogenkopf (X 147)
UA_X = (FORE_SOCKET[0], L2 - 84.0); UA_R = (160.0,)

def oberarm_schale(seite):  return schale(*OA_X, OA_R, seite, OA_WALL, OA_ANSCHLUSS)
def unterarm_schale(seite): return schale(*UA_X, UA_R, seite)
