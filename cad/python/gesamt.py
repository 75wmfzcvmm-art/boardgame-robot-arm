"""Gesamtbaugruppe in beliebiger Pose, Kollisionspruefung, Umgebung (Basis-Platzhalter, Brett, Figuren)."""
import math, itertools, cadquery as cq
from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir, gp_Vec
from params import *
from arm import box
import arm, verkleidung as vk, teil1_schulter as t1, huelle, kin, ellbogen as eb, hand3 as h3, sts3032 as S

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
    c["servohalter"] = t1.servohalter().val(); c["servohalter2"] = t1.servohalter(SERVO2_XP, vorne=True).val()
    c["scheibe40"] = t1.scheibe_klein_welt(); c["scheibe40_2"] = t1.scheibe_klein_welt(SERVO2_XP)
    c["haube"] = huelle.haube().val(); c["deckel_r"] = huelle.wangendeckel(1).val(); c["deckel_l"] = huelle.wangendeckel(-1).val()
    import schulter_gehaeuse as SG   # V3.7: Schultergehaeuse ersetzt Haube, Wangendeckel und Frontabdeckung
    c["gehaeuse_r"] = SG.halbschale(1).val(); c["gehaeuse_l"] = SG.halbschale(-1).val()
    c["abdeckung_v"] = huelle.abdeckung_vorne().val()
    c["nabe"] = arm.oberarm_nabe().val()
    c["kopf_l"] = eb.ellbogenkopf(L1, "l").val(); c["kopf_r"] = eb.ellbogenkopf(L1, "r").val()
    c["abd_l"] = eb.riemenabdeckung(L1, -1).val(); c["abd_r"] = eb.riemenabdeckung(L1, 1).val()
    c["scheibe_ea"] = eb._scheibe40(L1, -1); c["scheibe_eb"] = eb._scheibe40(L1, 1)
    c["lager_el"] = eb.ellbogen_lager(-1, L1); c["lager_er"] = eb.ellbogen_lager(1, L1)
    c["riemen_a"] = eb.riemen(L1, -1); c["riemen_b"] = eb.riemen(L1, 1)
    c["welle_e"] = eb.cyl_y(0, 0, SHAFT_D/2, -eb.SHAFT_E/2, eb.SHAFT_E/2).val()
    c["oa_l"] = vk.oberarm_schale(-1).val(); c["oa_r"] = vk.oberarm_schale(1).val()
    c["ua_l"] = eb.unterarm_links().val(); c["ua_r"] = eb.unterarm_rechts().val()
    c["uah_l"] = eb.unterarm_haube(-1).val(); c["uah_r"] = eb.unterarm_haube(1).val()
    c["ua_v"] = eb.unterarm_vorne().val(); c["lager"] = eb.rohr_lager()
    c["hand"] = h3.hand_koerper().val(); c["zinke"] = h3.hand_lagerzinke().val()
    import kamera as KAM
    c["kam_halter"] = KAM.kamera_halter().val(); c["kamera"] = KAM.kamera_dummy()
    import greifer2 as g2
    c["g_basis"] = g2.greifer_basis().val(); c["g_fuehrung"] = g2.greifer_fuehrung().val(); c["ritzel"] = g2.ritzel_gestellt()
    c["zst_o"] = g2.zahnstange(g2.G_POSE).val(); c["zst_u"] = g2.unten(c["zst_o"])
    c["finger_o"] = g2.finger(g2.G_POSE).val(); c["finger_u"] = g2.unten(c["finger_o"])
    c["rollflansch"] = h3.rollflansch().val()
    c["lager_roll"] = (cq.Workplane("YZ").workplane(offset=h3.RB_X0).circle(h3.RBRG[1]/2).circle(h3.RBRG[0]/2).extrude(h3.RBRG[2])).val()
    c["lager_nick"] = eb.cyl_y(0, 0, 11.0, *h3.PIN_BRG).cut(eb.cyl_y(0, 0, 4.0, 0, 40)).val()
    c["stift"] = eb.cyl_y(0, 0, 4.0, 12.0, 28.0).val()
    c["servo"] = arm.servo_solid(); c["servo_k"] = S.solid()
    import basis as BA
    c["basis"] = BA.gehaeuse().val(); c["basis_deckel"] = BA.deckel().val(); c["manschette"] = BA.manschette().val()
    c["anschlag_l"] = BA.brettanschlag(1).val(); c["anschlag_r"] = BA.brettanschlag(-1).val()
    c["tt_unten"], c["tt_oben"] = BA.drehteller()
    c["servo_basis"] = c["servo"].moved(cq.Location(BA.servo_trsf()))
    # V3.5 Elektronik (Platzhalter): Wandler Pololu D36V50F6 und Verteiler im vorderen Unterarm, Servo-Treiber in der Basis
    c["wandler"] = box(187.0, 212.0, -10.0, 15.0, -4.75, 4.75).val()
    c["verteiler"] = box(213.0, 231.0, -6.0, 8.0, -4.0, 4.0).val()
    c["treiber"] = box(BA.BOARD_C[0] - 18, BA.BOARD_C[0] + 18, -28.0, 28.0, BA.Z_FLOOR + BA.COVER_T + BA.STANDOFF_H, BA.Z_FLOOR + BA.COVER_T + BA.STANDOFF_H + 12).val()
    c["welle"] = cq.Workplane("XZ").center(*SHOULDER).circle(SHAFT_D/2).extrude(40, both=True).val()   # 8 h6 x 80
    return c

COL = {"manschette":"#3a3d42","anschlag_l":"#2b2f36","anschlag_r":"#2b2f36","basis":"#2b2f36","basis_deckel":"#2b2f36","tt_unten":"silver","tt_oben":"silver","grundplatte":"steelblue","wange_r":"darkorange","wange_l":"darkorange","servohalter":"seagreen","servohalter2":"seagreen",
       "scheibe40":"gold","scheibe40_2":"gold","haube":"#2b2f36","deckel_r":"#2b2f36","deckel_l":"#2b2f36","abdeckung_v":"#2b2f36","gehaeuse_r":"#eceef0","gehaeuse_l":"#eceef0",
       "nabe":"darkorange","rohr1":"#b8bcc2","abd_l":"#eef0f2","abd_r":"#eef0f2","scheibe_ea":"gold","scheibe_eb":"gold","lager_el":"silver","lager_er":"silver","welle_e":"silver","riemen_a":"#202020","riemen_b":"#202020","kopf_l":"seagreen","kopf_r":"seagreen","uah_l":"#eef0f2","uah_r":"#eef0f2","ua_l":"darkorange","ua_r":"darkorange","ua_v":"steelblue",
       "lager":"silver","hand":"darkorange","kam_halter":"darkorange","kamera":"#1a3d1a","zinke":"darkorange","g_basis":"#4a4f57","g_fuehrung":"#4a4f57","ritzel":"#4a4f57","zst_o":"#4a4f57","zst_u":"#4a4f57","finger_o":"#202020","finger_u":"#202020","rollflansch":"#4a4f57","lager_roll":"silver","lager_nick":"silver","stift":"silver","backe":"gold","welle":"silver",
       "oa_l":"#eef0f2","oa_r":"#eef0f2"}

def pose_from_target(x, y, z, modus="senkrecht", roll=0.0):
    return kin.gelenke(x, y, z, modus, roll)

def frames(yaw, a1, a2, a4, a5, a6):
    B = T_rotz(yaw)
    L1T = mul(B, T_tr(SHOULDER[0], 0, SHOULDER[1]), T_roty(-a1))
    L2T = mul(L1T, T_tr(L1, ARM_YOFF, 0), T_roty(-a2))
    L2bT = mul(L2T, T_rotx(a4))
    L3T = mul(L2bT, T_tr(L2, 0, 0), T_roty(-a5))
    L4T = mul(L3T, T_tr(h3.X_ROLL, 0, 0), T_rotx(a6))
    return B, L1T, L2T, L2bT, L3T, L4T

def _tf(sh): return sh.wrapped.Transformation()

def assemble(yaw, a1, a2, a4=0.0, a5=0.0, a6=0.0, covers=True):
    P = parts()
    B, L1T, L2T, L2bT, L3T, L4T = frames(yaw, a1, a2, a4, a5, a6)
    out = []
    fixed = ["grundplatte","wange_r","wange_l","servohalter","servohalter2","scheibe40","scheibe40_2","welle"] + \
            (["gehaeuse_r","gehaeuse_l"] if covers else [])
    for k in fixed: out.append((k, place(P[k], B)))
    for k in ("basis", "basis_deckel", "tt_unten", "servo_basis", "treiber", "manschette", "anschlag_l", "anschlag_r"): out.append((k, P[k]))
    out.append(("tt_oben", place(P["tt_oben"], B)))
    out.append(("servo_schulter", place(P["servo"], mul(B, _tf(t1.servo_to_world())))))
    out.append(("servo_schulter2", place(P["servo"], mul(B, _tf(t1.servo_to_world(SERVO2_XP))))))
    for k in ("nabe","kopf_l","kopf_r","scheibe_ea","scheibe_eb","lager_el","lager_er","riemen_a","riemen_b") + (("abd_l","abd_r","oa_l","oa_r") if covers else ()): out.append((k, place(P[k], L1T)))
    out.append(("servo_ellbogen", place(P["servo"], mul(L1T, eb.servo_a_trsf(L1)))))
    out.append(("servo_ellbogen2", place(P["servo"], mul(L1T, eb.servo_b_trsf(L1)))))
    for k in ("ua_l","ua_r","welle_e") + (("uah_l","uah_r") if covers else ()): out.append((k, place(P[k], L2T)))
    out.append(("servo_unterarm", place(P["servo"], mul(L2T, eb.r4_trsf()))))
    for k in ("ua_v","lager"): out.append((k, place(P[k], L2bT if k == "ua_v" else L2T)))
    for k in ("wandler", "verteiler"): out.append((k, place(P[k], L2bT)))
    out.append(("servo_nicken", place(P["servo_k"], mul(L2bT, eb.p_trsf()))))
    out.append(("stift", place(P["stift"], mul(L2bT, T_tr(L2, 0, 0)))))
    for k in ("hand","zinke","lager_roll","lager_nick","kam_halter","kamera"): out.append((k, place(P[k], L3T)))
    out.append(("servo_rollen", place(P["servo_k"], mul(L3T, h3.roll_trsf()))))
    for k in ("g_basis","g_fuehrung","ritzel","zst_o","zst_u","finger_o","finger_u","rollflansch"): out.append((k, place(P[k], L4T)))
    import greifer2 as g2
    out.append(("servo_greifer", place(P["servo_k"], mul(L4T, g2.greifer_servo_trsf()))))
    return out

# ------------------------------------------------------------------ Umgebung (Platzhalter)
def umgebung():
    env = []
    TABLE_Z = BOARD_Z - 15.0
    # V3.5: Basis und Drehteller sind jetzt echte Teile (basis.py)
    z0 = BOARD_Z
    x0 = BOARD_EDGE
    frame = (cq.Workplane("XY").workplane(offset=TABLE_Z).center(x0 + 4*SQUARE, 0).rect(8*SQUARE+30, 8*SQUARE+30).extrude(z0-TABLE_Z)
             .cut(cq.Workplane("XY").workplane(offset=TABLE_Z-1).center(x0 + 4*SQUARE, 0).rect(8*SQUARE, 8*SQUARE).extrude(z0-TABLE_Z+2)))
    env.append(("brett_rahmen", frame.val(), "#6b4a2e"))
    light = dark = None
    for i in range(8):
        for j in range(8):
            sq = cq.Workplane("XY").workplane(offset=TABLE_Z).center(x0+(i+0.5)*SQUARE, (j-3.5)*SQUARE).rect(SQUARE, SQUARE).extrude(z0-TABLE_Z).val()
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
IGNORE = {frozenset(p) for p in [("basis","manschette"),("welle","nabe"),("servo_schulter","scheibe40"),("servo_schulter2","scheibe40_2"),
          ("servo_schulter","servohalter"),("servo_schulter2","servohalter2"),
          ("servo_ellbogen","kopf_l"),("servo_ellbogen2","kopf_r"),("servo_ellbogen","kopf_r"),("servo_ellbogen2","kopf_l"),
          ("servo_ellbogen","scheibe_ea"),("servo_ellbogen2","scheibe_eb"),("kopf_l","kopf_r"),("oa_l","nabe"),("oa_r","nabe"),
          ("gehaeuse_r","gehaeuse_l"),("abd_l","kopf_l"),("abd_r","kopf_r"),("abd_l","kopf_r"),("abd_r","kopf_l"),
          ("lager_el","kopf_l"),("lager_er","kopf_r"),("lager_el","kopf_r"),("lager_er","kopf_l"),
          ("lager_el","welle_e"),("lager_er","welle_e"),("lager_el","ua_l"),("lager_er","ua_r"),
          ("welle_e","ua_l"),("welle_e","ua_r"),
          ("oa_l","kopf_l"),("oa_r","kopf_l"),("oa_l","kopf_r"),("oa_r","kopf_r"),
          ("servo_unterarm","ua_l"),("servo_unterarm","ua_r"),("servo_unterarm","ua_v"),
          ("lager","ua_l"),("lager","ua_r"),("lager","ua_v"),("ua_l","ua_r"),
          ("uah_l","uah_r"),("uah_l","ua_l"),("uah_r","ua_r"),("uah_l","ua_r"),("uah_r","ua_l"),
          ("servo_nicken","ua_v"),("servo_nicken","hand"),("servo_rollen","hand"),("servo_rollen","greifer"),
          ("servo_greifer","g_basis"),("servo_greifer","g_fuehrung"),("servo_greifer","ritzel"),("g_basis","g_fuehrung"),
          ("zst_o","g_fuehrung"),("zst_u","g_fuehrung"),("zst_o","finger_o"),("zst_u","finger_u"),
          ("rollflansch","servo_rollen"),("rollflansch","g_basis"),("rollflansch","lager_roll"),("lager_roll","hand"),
          ("riemen_a","scheibe_ea"),("riemen_b","scheibe_eb"),("riemen_a","ua_l"),("riemen_b","ua_r"),
          ("kam_halter","hand"),("kamera","kam_halter"),("lager_nick","zinke"),("lager_nick","stift"),("stift","ua_v"),("stift","zinke")]}
