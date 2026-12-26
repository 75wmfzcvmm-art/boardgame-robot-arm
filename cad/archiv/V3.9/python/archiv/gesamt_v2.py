"""Gesamtbaugruppe in beliebiger Pose, Kollisionspruefung, Umgebung (Basis-Platzhalter, Brett, Figuren)."""
import math, itertools, cadquery as cq
from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir, gp_Vec
from params import *
import arm, hand, verkleidung as vk, teil1_schulter as t1, huelle, kin

def T_rotz(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,0,1)), a); return t
def T_rotx(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(1,0,0)), a); return t
def T_roty(a):  t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,1,0)), a); return t
def T_tr(x,y,z): t = gp_Trsf(); t.SetTranslation(gp_Vec(x,y,z)); return t
def mul(*ts):
    r = gp_Trsf()
    for t in ts: r = r.Multiplied(t)
    return r
def place(shape, trsf):
    s = shape.val() if hasattr(shape, "val") else shape
    return s.moved(cq.Location(trsf))

_cache = {}
def parts():
    if _cache: return _cache
    c = _cache
    c["grundplatte"] = t1.grundplatte().val(); c["wange_r"] = t1.wange(1).val(); c["wange_l"] = t1.wange(-1).val()
    c["servohalter"] = t1.servohalter().val(); c["scheibe40"] = t1.scheibe_klein_welt()
    c["haube"] = huelle.haube().val(); c["deckel_r"] = huelle.wangendeckel(1).val(); c["deckel_l"] = huelle.wangendeckel(-1).val()
    c["nabe"] = arm.oberarm_nabe().val(); c["rohr1"] = arm.rohr(*arm.TUBE1_X).val()
    c["halter_e"] = arm.halter(L1).val()
    c["u_h"] = arm.unterarm_horn().val(); c["u_i"] = arm.unterarm_idler().val(); c["rohr2"] = arm.rohr(*arm.TUBE2_X).val()
    c["halter_w"] = arm.halter(L2).val()
    c["n_h"] = hand.nickgabel_horn().val(); c["n_i"] = hand.nickgabel_idler().val()
    c["gkoerper"] = hand.greiferkoerper().val(); c["backe"] = hand.greiferbacke().val()
    c["oa_l"] = vk.oberarm_schale(-1).val(); c["oa_r"] = vk.oberarm_schale(1).val()
    c["ua_l"] = vk.unterarm_schale(-1).val(); c["ua_r"] = vk.unterarm_schale(1).val()
    c["servo"] = arm.servo_solid()
    c["welle"] = cq.Workplane("XZ").center(*SHOULDER).circle(SHAFT_D/2).extrude(37, both=True).val()
    return c

COL = {"grundplatte":"steelblue","wange_r":"darkorange","wange_l":"darkorange","servohalter":"seagreen","scheibe40":"gold",
       "haube":"#2b2f36","deckel_r":"#2b2f36","deckel_l":"#2b2f36","nabe":"darkorange","rohr1":"#b8bcc2","halter_e":"seagreen",
       "u_h":"darkorange","u_i":"darkorange","rohr2":"#b8bcc2","halter_w":"seagreen","n_h":"darkorange","n_i":"darkorange",
       "gkoerper":"steelblue","backe":"gold","servo":"#3a3a3a","welle":"silver",
       "oa_l":"#eef0f2","oa_r":"#eef0f2","ua_l":"#eef0f2","ua_r":"#eef0f2"}

def pose_from_target(x, y, z, modus="senkrecht", roll=0.0):
    return kin.gelenke(x, y, z, modus, roll)

def assemble(yaw, a1, a2, a3, a4=0.0, covers=True):
    P = parts()
    B = T_rotz(yaw)
    L1T = mul(B, T_tr(SHOULDER[0], 0, SHOULDER[1]), T_roty(-a1))
    L2T = mul(L1T, T_tr(L1, 0, 0), T_roty(-a2))
    L3T = mul(L2T, T_tr(L2, 0, 0), T_roty(-a3))
    L4T = mul(L3T, T_tr(hand.X_ROLL_HORN, 0, 0), T_rotx(a4))
    out = []
    fixed = ["grundplatte","wange_r","wange_l","servohalter","scheibe40","welle"] + (["haube","deckel_r","deckel_l"] if covers else [])
    for k in fixed: out.append((k, place(P[k], B)))
    out.append(("servo_schulter", place(P["servo"], mul(B, _t1_servo()))))
    for k in ("nabe","rohr1","halter_e") + (("oa_l","oa_r") if covers else ()): out.append((k, place(P[k], L1T)))
    out.append(("servo_ellbogen", place(P["servo"], mul(L1T, arm.joint_servo_trsf(L1)))))
    for k in ("u_h","u_i","rohr2","halter_w") + (("ua_l","ua_r") if covers else ()): out.append((k, place(P[k], L2T)))
    out.append(("servo_nicken", place(P["servo"], mul(L2T, arm.joint_servo_trsf(L2)))))
    for k in ("n_h","n_i"): out.append((k, place(P[k], L3T)))
    out.append(("servo_rollen", place(P["servo"], mul(L3T, hand.roll_servo_trsf()))))
    for k in ("gkoerper","backe"): out.append((k, place(P[k], L4T)))
    out.append(("servo_greifer", place(P["servo"], mul(L4T, hand.greifer_servo_trsf()))))
    return out

def _t1_servo():
    return t1.servo_to_world().wrapped.Transformation()

# ------------------------------------------------------------------ Umgebung (Platzhalter)
def umgebung():
    env = []
    housing = (cq.Workplane("XY").workplane(offset=-48).circle(148.5/2).extrude(43)
               .cut(cq.Workplane("XY").workplane(offset=-8).rect(95.4, 95.4).extrude(3)))
    env.append(("basis_gehaeuse", housing.val(), "#5b6470"))
    env.append(("drehteller", cq.Workplane("XY").workplane(offset=-8).rect(93, 93).extrude(7.5).val(), "#8a8f96"))
    z0 = BOARD_Z
    x0 = BOARD_EDGE
    frame = (cq.Workplane("XY").workplane(offset=-48).center(x0 + 4*SQUARE, 0).rect(8*SQUARE+30, 8*SQUARE+30).extrude(z0+48)
             .cut(cq.Workplane("XY").workplane(offset=-49).center(x0 + 4*SQUARE, 0).rect(8*SQUARE, 8*SQUARE).extrude(z0+50)))
    env.append(("brett_rahmen", frame.val(), "#6b4a2e"))
    light = dark = None
    for i in range(8):
        for j in range(8):
            sq = cq.Workplane("XY").workplane(offset=-48).center(x0+(i+0.5)*SQUARE, (j-3.5)*SQUARE).rect(SQUARE, SQUARE).extrude(z0+48).val()
            if (i+j) % 2: light = sq if light is None else light.fuse(sq)
            else: dark = sq if dark is None else dark.fuse(sq)
    env.append(("felder_hell", light, "#e8d5b0")); env.append(("felder_dunkel", dark, "#9a6a43"))
    return env

def figur(kind, x, y, z):
    H = {"p":50,"r":55,"n":60,"b":70,"q":85,"k":95}[kind]
    rb = 0.21*H if kind != "p" else 11
    prof = [(0,0),(rb,0),(rb,4),(rb*0.75,7),(rb*0.42,H*0.55),(rb*0.6,H*0.62),(rb*0.42,H*0.68),(rb*0.5,H*0.9),(0,H)]
    s = cq.Workplane("XZ").polyline(prof).close().revolve(360, (0,0,0), (0,1,0))
    return s.translate((x, y, z)).val()

def figuren(skip=()):
    out = []; back = "rnbqkbnr"
    for f in range(8):
        for rank, kind, col in [(0, back[f], "w"), (1, "p", "w"), (6, "p", "b"), (7, back[f], "b")]:
            if (f, rank) in skip: continue
            x, y, z = kin.target(f, rank, 0)
            out.append((f"fig_{f}{rank}", figur(kind, x, y, z), "#f2efe6" if col == "w" else "#262626"))
    return out

def kollisionen(items, ignore=()):
    """Paarweise Ueberschneidungen > 1 mm^3 (Bounding-Box-Vorfilter)."""
    res = []
    for (a, sa), (b, sb) in itertools.combinations(items, 2):
        if frozenset((a, b)) in ignore: continue
        ba, bb = sa.BoundingBox(), sb.BoundingBox()
        if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin:
            continue
        v = sa.intersect(sb).Volume()
        if v > 1.0: res.append((a, b, round(v, 1)))
    return res

# gewollte Kontakte (Welle in Nabe, Servohorn in Gabel, Rohre in Aufnahmen usw. beruehren sich nur)
IGNORE = {frozenset(p) for p in [("welle","nabe"),("servo_schulter","scheibe40"),("servo_ellbogen","u_h"),("servo_ellbogen","u_i"),
          ("servo_nicken","n_h"),("servo_nicken","n_i"),("servo_rollen","gkoerper"),("servo_greifer","backe"),("servo_greifer","gkoerper"),
          ("servo_ellbogen","halter_e"),("servo_nicken","halter_w"),("servo_schulter","servohalter"),
          ("servo_rollen","n_h"),("servo_rollen","n_i")]}
