"""Hand: Nickgelenk-Gabel (Glied 3) mit Aufnahme fuer den Rollservo, Greifer (Glied 4) auf dem Rollservo.
Glied 3: Ursprung = Nickachse (lokal Y), +X entlang Greiferachse. Rollservo-Welle liegt auf der X-Achse.
Glied 4: Ursprung = Hornflaeche des Rollservos, dreht um lokal X; Backen schliessen entlang lokal Y."""
import math, cadquery as cq
from OCP.gp import gp_Trsf
from params import *
from arm import (box, cyl_y, holes_y, horn_pts, Y_HORNFACE, Y_PRONG_IN_H, Y_PRONG_OUT_H, Y_IDLER,
                 Y_PRONG_IN_I, Y_PRONG_OUT_I, GAP_ROT)

# ---------------- Rollservo im Glied 3
ROLL_CASE_X0 = 32.0                               # Gehaeuseunterseite (Steckerseite) bei X
_D = ROLL_CASE_X0 - (-15.8)                       # X = z_s + _D
X_ROLL_TOP = SERVO_CASE_TOP + _D                  # 64.8 Gehaeuse-Oberseite
X_ROLL_HORN = HORN_FACE + _D                      # 66.5 Hornflaeche = Ursprung Glied 4
PLATE_X1 = X_ROLL_TOP + 4.0                       # Rollplatte 4 mm
Z_BOT, Z_TOP = -19.0, 44.0                        # Rahmen unten / oben

def roll_servo_trsf():
    """Servo-x -> -Z, Servo-y -> +Y, Servo-z -> +X; Welle auf der X-Achse."""
    t = gp_Trsf()
    t.SetValues(0, 0, 1, _D,
                0, 1, 0, 0,
                -1, 0, 0, SERVO_SHAFT_OFF)
    return t

def roll_mount_pts():
    return [(ys, SERVO_SHAFT_OFF - xs) for xs, ys in SERVO_MOUNT]     # (Y, Z)

def holes_x(pts_yz, d, x0, x1):
    return cq.Workplane("YZ").workplane(offset=x0).pushPoints(pts_yz).circle(d/2).extrude(x1 - x0)

def _side_profile(y0, y1):
    p = cq.Workplane("XZ").workplane(offset=-y0).circle(13).extrude(-(y1 - y0))
    p = p.union(box(0, PLATE_X1, y0, y1, -11, 11))
    p = p.union(box(28, PLATE_X1, y0, y1, Z_BOT, Z_TOP))
    return p

JOINT = [(42.0, -15.0), (58.0, -15.0), (42.0, 40.0), (58.0, 40.0)]   # (X, Z) Schrauben quer

def _frame(y0, y1):
    f = box(X_ROLL_TOP, PLATE_X1, y0, y1, Z_BOT, Z_TOP)                     # Rollplatte
    f = f.union(box(28, PLATE_X1, y0, y1, Z_BOT, -11))                     # Steg unten
    f = f.union(box(28, PLATE_X1, y0, y1, 36, Z_TOP))                      # Steg oben
    return f

def _roll_cuts(f):
    f = f.cut(holes_x([(0, 0)], HORN_D + 2.5, X_ROLL_TOP - 1, PLATE_X1 + 1))
    mp = roll_mount_pts()
    f = f.cut(holes_x(mp, M2_CLEAR, X_ROLL_TOP - 1, PLATE_X1 + 1))
    f = f.cut(holes_x(mp, M2_HEAD_D, PLATE_X1 - M2_HEAD_CB, PLATE_X1 + 1))
    return f

def nickgabel_horn():
    g = cyl_y(0, 0, 19.5/2, Y_PRONG_IN_H, Y_HORNFACE)
    g = g.union(_side_profile(Y_PRONG_OUT_H, Y_PRONG_IN_H)).union(_frame(Y_PRONG_OUT_H, 0))
    g = _roll_cuts(g)
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y_PRONG_OUT_H - 1, Y_HORNFACE + 0.1))
    cb = (Y_HORNFACE - Y_PRONG_OUT_H) - 3.4
    g = g.cut(holes_y(hp, M3_HEAD_D, Y_PRONG_OUT_H - 1, Y_PRONG_OUT_H + cb))
    g = g.cut(cyl_y(0, 0, 3.4, Y_HORNFACE - HORN_SCREW_HEAD[1] - 0.5, Y_HORNFACE + 0.1))
    g = g.cut(holes_y(JOINT, M3_CLEAR, Y_PRONG_OUT_H - 1, 0.1))
    g = g.cut(holes_y(JOINT, M3_HEAD_D, Y_PRONG_OUT_H - 1, -14.0))        # M3x20: 14 + 6 im Einsatz
    return g

def nickgabel_idler():
    g = cyl_y(0, 0, 10, Y_IDLER, Y_PRONG_IN_I)
    g = g.union(_side_profile(Y_PRONG_IN_I, Y_PRONG_OUT_I)).union(_frame(0, Y_PRONG_OUT_I))
    g = _roll_cuts(g)
    hp = horn_pts()
    g = g.cut(holes_y(hp, 3.2, Y_IDLER - 0.1, Y_PRONG_OUT_I + 1))
    g = g.cut(holes_y(hp, M3_HEAD_D, Y_IDLER + 14.4, Y_PRONG_OUT_I + 1))
    g = g.cut(cyl_y(0, 0, 3.4, Y_IDLER - 0.1, Y_IDLER + 1.0))
    g = g.cut(holes_y(JOINT, INSERT_HOLE, -0.1, INSERT_DEPTH))
    g = g.cut(holes_y(JOINT, 3.2, -0.1, INSERT_DEPTH + 3))
    return g

# ---------------- Greifer (Glied 4)
FL_X0, FL_X1 = 3.1, 8.1           # Flanschscheibe
GS_X, GS_Y = 21.5, -12.5          # Greiferservo-Welle
GRIP_X = 60.0                     # Greifpunkt
PAD_HALF = 10.0                   # Backenabstand in Nullstellung / 2
L_GRIP_NEW = X_ROLL_HORN + GRIP_X

def greifer_servo_trsf():
    """Servo-x -> -Y, Servo-y -> -X, Servo-z -> -Z; Gehaeuse-Oberseite auf der Platte (Z = 2)."""
    t = gp_Trsf()
    t.SetValues(0, -1, 0, GS_X,
                -1, 0, 0, GS_Y + SERVO_SHAFT_OFF,
                0, 0, -1, 2 + SERVO_CASE_TOP)
    return t

def _gs_mount():
    return [(GS_X - ys, GS_Y - (xs - SERVO_SHAFT_OFF)) for xs, ys in SERVO_MOUNT]

def _horn45(cx, cy):
    r = HORN_PCD/2/math.sqrt(2)
    return [(cx + r, cy + r), (cx - r, cy + r), (cx + r, cy - r), (cx - r, cy - r)]

def greiferkoerper():
    """Flansch auf dem Rollhorn + Greiferplatte + fester Finger (ein Druckteil)."""
    b = cq.Workplane("YZ").workplane(offset=0).circle(19.5/2).extrude(FL_X0)
    b = b.union(cq.Workplane("YZ").workplane(offset=FL_X0).circle(23).extrude(FL_X1 - FL_X0))
    b = b.union(box(FL_X1 - 0.5, 38, -26, 26, -2, 2))                             # Platte
    for s in (1, -1):                                                            # Rippen
        b = b.union(cq.Workplane("XZ").workplane(offset=-(s*25 - 1)).polyline([(FL_X1-0.5, 2), (20, 2), (FL_X1-0.5, 16)]).close().extrude(-2))
    b = b.union(box(30, GRIP_X + 12, PAD_HALF, PAD_HALF + 8, -2, 2))              # fester Finger
    b = b.union(box(30, GRIP_X - 12, PAD_HALF, PAD_HALF + 8, -8, -2))             # Rippe darunter
    b = b.union(box(GRIP_X - 12, GRIP_X + 12, PAD_HALF, PAD_HALF + 4, -12, 12))   # Backe
    # Rollhorn-Schrauben (45 Grad), 3,4 mm unter dem Kopf, Werkzeugzugang durch die Platte
    hp = [(y, z) for y, z in _horn45(0, 0)]
    b = b.cut(holes_x(hp, 3.2, -0.1, FL_X1 + 1))
    b = b.cut(holes_x(hp, M3_HEAD_D, 3.4, 40))
    b = b.cut(cq.Workplane("YZ").circle(3.4).extrude(HORN_SCREW_HEAD[1] + 0.5))
    # Greiferservo: Hornloch, M2 mit Senkung unten
    b = b.cut(cq.Workplane("XY").workplane(offset=-3).center(GS_X, GS_Y).circle(HORN_D/2 + 1.25).extrude(6))
    mp = _gs_mount()
    b = b.cut(cq.Workplane("XY").workplane(offset=-3).pushPoints(mp).circle(M2_CLEAR/2).extrude(6))
    b = b.cut(cq.Workplane("XY").workplane(offset=-3).pushPoints(mp).circle(M2_HEAD_D/2).extrude(1 + M2_HEAD_CB))
    return b

def greiferbacke():
    hz = 2 - (HORN_FACE - SERVO_CASE_TOP)            # Hornflaeche Z = 0.3
    z1 = -2 - GAP_ROT; z0 = z1 - 5
    b = cq.Workplane("XY").workplane(offset=z1).center(GS_X, GS_Y).circle(19.5/2).extrude(hz - z1)
    b = b.union(cq.Workplane("XY").workplane(offset=z0).center(GS_X, GS_Y).circle(13).extrude(5))
    b = b.union(cq.Workplane("XY").workplane(offset=z0).polyline(
        [(GS_X + 6, GS_Y + 11), (GRIP_X - 12, -PAD_HALF), (GRIP_X + 12, -PAD_HALF), (GRIP_X + 12, -PAD_HALF - 6),
         (GRIP_X - 6, -PAD_HALF - 8), (GS_X + 4, GS_Y - 12)]).close().extrude(5))
    b = b.union(box(GRIP_X - 12, GRIP_X + 12, -PAD_HALF - 4, -PAD_HALF, -12, 12))
    hp = _horn45(GS_X, GS_Y)
    b = b.cut(cq.Workplane("XY").workplane(offset=z0 - 1).pushPoints(hp).circle(3.2/2).extrude(20))
    b = b.cut(cq.Workplane("XY").workplane(offset=z0 - 1).pushPoints(hp).circle(M3_HEAD_D/2).extrude((hz - 3.4) - (z0 - 1)))
    b = b.cut(cq.Workplane("XY").workplane(offset=hz - 2.0).center(GS_X, GS_Y).circle(3.4).extrude(3))
    return b
