"""Gesamtbaugruppe V4: Teile je Glied, Lage in beliebiger Pose, Kollisionen, Massen."""
import itertools, functools
from arm import *
import raeder as RD, turm as TU, oberarm as OA, unterarm as UA, hand3 as H3, hand4 as H4, greifer2 as G2, kamera as KA, sts3032 as S3, basis as BA, kin

W1_NULL = 0.0
def frames(yaw=0.0, a1=0.0, a2=0.0, a4=0.0, a5=0.0, a6=0.0):
    B = T_rotz(yaw)
    F1 = mul(B, T_tr(SHOULDER[0], 0, SHOULDER[1]), T_roty(-a1)); F2 = mul(F1, T_tr(L1, 0, 0), T_roty(-a2)); F2b = mul(F2, T_rotx(a4))
    F3 = mul(F2b, T_tr(L2, 0, 0), T_roty(-a5)); F4 = mul(F3, T_tr(H3.X_ROLL, 0, 0), T_rotx(a6))
    return {"W": gp_Trsf(), "B": B, "L1": F1, "L2": F2, "L2b": F2b, "L3": F3, "L4": F4}
ry = lambda x, y, z: mul(T_tr(x, y, z), T_rotx(-math.pi/2))          # Lager: Achse z -> +Y
rx = lambda x: mul(T_tr(x, 0, 0), T_roty(math.pi/2))
WF_S, WF_E = -146.0, 90.0                                               # Kabelfenster in den Zapfen (Oberarmrahmen)

@functools.lru_cache(None)
def teile():
    """{schluessel: (glied, form, art, name)}  art: druck/servo/lager/elektronik"""
    P = {}
    def add(k, glied, form, art, name): P[k] = (glied, val(form), art, name)
    alt = lambda s: val(s).translate(cq.Vector(0, 0, OLD_Z)); sv = servo_solid(); s3 = S3.solid(); l6, l4 = lager(B06), lager(B04)
    add("basis", "W", alt(BA.gehaeuse()), "druck", "T0-1 Basisgehäuse"); add("basis_deckel", "W", alt(BA.deckel()), "druck", "T0-2 Bodendeckel")
    add("treiberplatte", "W", alt(BA.treiberplatte()), "druck", "T0-5 Treiberplatte"); add("lagerturm", "W", TU.lagerturm(), "druck", "T0-6 Lagerturm")
    add("anschlag_l", "W", alt(BA.brettanschlag(1)), "druck", "T0-4 Brettanschlag links"); add("anschlag_r", "W", alt(BA.brettanschlag(-1)), "druck", "T0-4 Brettanschlag rechts")
    z = BA.ADP_Z + BA.ADP_T + BA.ADP_BOSS
    add("treiber", "W", alt(box(BA.BOARD_C[0] - BA.BOARD_W/2, BA.BOARD_C[0] + BA.BOARD_W/2, -BA.BOARD_L/2, BA.BOARD_L/2, z, z + 12)), "elektronik", "Servo-Treiber")
    add("servo1", "W", alt(sv.moved(cq.Location(BA.servo_trsf()))), "servo", "Servo 1 Basis (STS3215)")
    add("lager_b4", "W", place(l6, T_tr(0, 0, Z_B0U)), "lager", "Lager 6806"); add("lager_b6", "W", place(l6, T_tr(0, 0, Z_B06)), "lager", "Lager 6806")
    add("drehscheibe", "B", TU.drehscheibe(), "druck", "T1-1 Drehscheibe"); add("turm_l", "B", TU.turm_links(), "druck", "T1-2 Turm links"); add("turm_r", "B", TU.turm_rechts(), "druck", "T1-3 Turm rechts")
    add("turm_schutz", "B", TU.turm_schutz(), "druck", "T1-4 Radschutz Schulter"); add("armauflage", "B", TU.armauflage(), "druck", "T1-6 Armauflage")
    add("servo2", "B", place(sv, TU.T_S2), "servo", "Servo 2 Schulter vorne (STS3215)"); add("servo3", "B", place(sv, TU.T_S3), "servo", "Servo 3 Schulter hinten (STS3215)")
    add("lager_s6", "B", place(l6, ry(0, Y_LW, ZS)), "lager", "Lager 6806"); add("lager_s4", "B", place(l4, ry(0, Y_RW - 7, ZS)), "lager", "Lager 6804")
    add("rad_s", "L1", RD.rad_mit_zapfen(Z_S, WF_S), "druck", "T2-1 Schulterrad 54 Z"); add("scheibe_s", "L1", RD.haltescheibe(), "druck", "T2-4 Haltescheibe")
    add("kappe_s", "B", val(TU.kappe()).translate(cq.Vector(0, 0, ZS)), "druck", "T1-5 Kappe")
    h = val(OA.haelfte()); e = OA.ellbogen_lage(); k = val(OA.kappe_arm())
    add("arm_u", "L1", h, "druck", "T2-5 Oberarmhälfte"); add("arm_o", "L1", place(h, e), "druck", "T2-5 Oberarmhälfte")
    add("verbinder", "L1", val(OA.verbinder()).translate(cq.Vector(L1/2, 0, 0)), "druck", "T2-6 Verbinder")
    add("kappe_au", "L1", k, "druck", "T2-7 Armkappe"); add("kappe_ao", "L1", place(k, e), "druck", "T2-7 Armkappe")
    add("rad_e", "L1", place(RD.rad_mit_zapfen(Z_E, WF_E), T_tr(L1, 0, 0)), "druck", "T2-2 Ellbogenrad 36 Z"); add("scheibe_e", "L1", place(RD.haltescheibe(), T_tr(L1, 0, 0)), "druck", "T2-4 Haltescheibe")
    add("ell_l", "L2", UA.ellbogen_links(), "druck", "T3-1 Ellbogen links"); add("ell_r", "L2", UA.ellbogen_rechts(), "druck", "T3-2 Ellbogen rechts")
    add("ell_schutz", "L2", UA.ellbogen_schutz(), "druck", "T3-7 Radschutz Ellbogen"); add("kappe_e", "L2", TU.kappe(), "druck", "T1-5 Kappe")
    add("servo4", "L2", place(sv, UA.T_S4), "servo", "Servo 4 Ellbogen (STS3215)")
    add("lager_e6", "L2", place(l6, ry(0, Y_LW, 0)), "lager", "Lager 6806"); add("lager_e4", "L2", place(l4, ry(0, Y_RW - 7, 0)), "lager", "Lager 6804")
    add("drehg", "L2", UA.drehgehaeuse(), "druck", "T3-3 Drehgehäuse"); add("servo5", "L2", place(sv, UA.T_S5), "servo", "Servo 5 Unterarm drehen (STS3215)")
    add("lager_46", "L2", place(l6, rx(X4_B0)), "lager", "Lager 6806")
    add("zapfen", "L2b", UA.drehzapfen(), "druck", "T3-4 Drehzapfen"); add("ua_v", "L2b", UA.unterarm_vorne(), "druck", "T3-5 Unterarm vorne"); add("deckel", "L2b", UA.deckel(), "druck", "T3-6 Kabeldeckel")
    add("servo6", "L2b", place(sv, UA.T_S6), "servo", "Servo 6 Nicken (STS3215)")
    add("wandler", "L2b", box(150, 183, -9, 9, -12.0, -6.6), "elektronik", "Wandler Mini560 Pro"); add("verteiler", "L2b", box(186, 200, -6, 6, -12.0, -4.0), "elektronik", "Verteiler")
    c_ = cq.Vector(H4.CAM_DX, 0, H4.CAM_DZ)
    add("handrumpf", "L3", H4.handrumpf(), "druck", "T4-1 Handrumpf"); add("handwinkel", "L3", H4.handwinkel(), "druck", "T4-2 Handwinkel")
    add("kam_halter", "L3", val(KA.kamera_halter()).translate(c_), "druck", "T4-9 Kamerahalter"); add("kamera", "L3", KA.kamera_dummy().translate(c_), "elektronik", "Kamera U20CAM-1080P")
    add("lager_roll", "L3", cq.Workplane("YZ").workplane(offset=H3.RB_X0).circle(16).circle(10).extrude(7), "lager", "Lager 6804"); add("servo7", "L3", place(s3, H3.roll_trsf()), "servo", "Servo 7 Rollen (STS3032)")
    add("rollflansch", "L4", H3.rollflansch(), "druck", "T4-5 Rollflansch"); add("g_basis", "L4", G2.greifer_basis(), "druck", "T4-3 Greifer-Basis"); add("g_fuehrung", "L4", G2.greifer_fuehrung(), "druck", "T4-4 Führungsgehäuse")
    add("servo8", "L4", place(s3, G2.greifer_servo_trsf()), "servo", "Servo 8 Greifer (STS3032)")
    return P

@functools.lru_cache(None)
def beweglich_g(g):
    zo, fo = val(G2.zahnstange(g)), val(G2.finger(g))
    return {"g_ritzel": ("L4", G2.ritzel_gestellt(g), "druck", "T4-6 Greiferritzel"), "zst_o": ("L4", zo, "druck", "T4-7 Zahnstange"), "zst_u": ("L4", G2.unten(zo), "druck", "T4-7 Zahnstange"),
            "finger_o": ("L4", fo, "druck", "T4-8 Finger (TPU)"), "finger_u": ("L4", G2.unten(fo), "druck", "T4-8 Finger (TPU)")}

@functools.lru_cache(None)
def _ritz(): return val(RD.ritzel())
def ritzel_pose(a1, a2):
    """Die drei Ritzel in der zur Pose passenden Zahnstellung: {key: (glied, form)}"""
    out = {}; r = _ritz()
    for k, sx in (("ritzel2", 1), ("ritzel3", -1)):
        phi = math.degrees(math.atan2(SV_Z - ZS, sx*SV_A)); out[k] = ("B", val(nach_y(r, sx*SV_A, SV_Z, Y_HORN, RD.ritzel_winkel(Z_S, phi, math.degrees(a1)))), "druck", "T2-3 Ritzel 18 Z")
    # Ellbogen: im Unterarmrahmen steht das (feste) Rad unter -a2
    out["ritzel4"] = ("L2", val(nach_y(r, -CD_E, 0, Y_HORN, RD.ritzel_winkel(Z_E, 180.0, -math.degrees(a2)))), "druck", "T2-3 Ritzel 18 Z")
    return out

def alle(pose, g=10.0):
    P = dict(teile()); P.update(beweglich_g(g)); P.update(ritzel_pose(pose[1], pose[2])); return P
def assemble(pose, g=10.0, ohne=()):
    F = frames(*pose); return {k: place(s[1], F[s[0]]) for k, s in alle(pose, g).items() if k not in ohne}

# gewollte Beruehrung mit Uebermass (Presssitz, Rastnase): Paar -> max. erlaubtes Volumen
OK = {frozenset(p): v for p, v in {("zst_o", "finger_o"): 60, ("zst_u", "finger_u"): 60,
      ("lager_b6", "drehscheibe"): 6, ("lager_b4", "drehscheibe"): 6, ("lager_s6", "rad_s"): 6, ("lager_s4", "rad_s"): 6, ("lager_e6", "rad_e"): 6, ("lager_e4", "rad_e"): 6, ("lager_46", "zapfen"): 6, ("lager_roll", "rollflansch"): 6}.items()}   # Lagersitze Uebermass 0
def kollisionen(items, nur=None, tol=0.6):
    res = []; L = [(k, s, s.BoundingBox()) for k, s in items.items()]
    for (a, sa, ba), (b, sb, bb) in itertools.combinations(L, 2):
        if nur and not nur(a, b): continue
        if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin: continue
        v = sa.intersect(sb).Volume()
        if v > OK.get(frozenset((a, b)), tol): res.append((a, b, round(v, 1)))
    return res

COL = {"druck": "#eceef0", "servo": "#1d1f22", "lager": "#b9bec6", "elektronik": "#1d6b3a"}
ORANGE = {"kappe_s", "kappe_e", "kappe_au", "kappe_ao", "finger_o", "finger_u", "ritzel2", "ritzel3", "ritzel4"}
DUNKEL = {"basis", "basis_deckel", "lagerturm", "anschlag_l", "anschlag_r", "g_basis", "g_fuehrung", "g_ritzel", "zst_o", "zst_u", "treiberplatte"}
GRAU = {"rad_s", "rad_e", "drehscheibe", "scheibe_s", "scheibe_e", "zapfen", "verbinder", "rollflansch"}
def farbe(k, art): return "#e8731a" if k in ORANGE else "#30353d" if k in DUNKEL else "#9aa1aa" if k in GRAU else COL[art]
def brett():
    x0 = BOARD_EDGE; a = box(x0 - 15, x0 + 8*SQUARE + 15, -4*SQUARE - 15, 4*SQUARE + 15, 0, BOARD_Z).cut(box(x0, x0 + 8*SQUARE, -4*SQUARE, 4*SQUARE, -1, 50)).val()
    F = {0: [], 1: []}
    for i in range(8):
        for j in range(8): F[(i + j) % 2].append(box(x0 + i*SQUARE, x0 + (i+1)*SQUARE, (j-4)*SQUARE, (j-3)*SQUARE, 0, BOARD_Z).val())
    return [(a, "#6b4a2e"), (cq.Compound.makeCompound(F[0]), "#9a6a43"), (cq.Compound.makeCompound(F[1]), "#e8d5b0")]
def figur(kind, x, y, z=BOARD_Z):
    H = {"p":50,"r":55,"n":60,"b":70,"q":85,"k":95}[kind]; rb = 0.21*H if kind != "p" else 11
    prof = [(0,0),(rb,0),(rb,4),(rb*0.75,7),(rb*0.42,H*0.55),(rb*0.6,H*0.62),(rb*0.42,H*0.68),(rb*0.5,H*0.9),(0,H)]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360, (0,0,0), (0,1,0)).translate((x, y, z)).val()
def figuren(skip=()):
    out = []
    for f in range(8):
        for r, k, c in ((0, "rnbqkbnr"[f], "#f2efe6"), (1, "p", "#f2efe6"), (6, "p", "#262626"), (7, "rnbqkbnr"[f], "#262626")):
            if (f, r) not in skip: x, y, _ = kin.target(f, r, 0); out.append((figur(k, x, y), c))
    return out
PICK, CARRY = 0.27*KING_H, KING_H + 15 + 0.5*KING_H
if __name__ == "__main__":
    import time; t = time.time(); P = teile(); print("Teile", len(P), round(time.time()-t))
    pose = kin.gelenke(*kin.target(4, 3, CARRY)); print([round(math.degrees(a), 1) for a in pose])
    it = assemble(pose); k = kollisionen(it); print("Kollisionen e4:", k)
    from bild import bild
    F = [(s, farbe(k, alle(pose)[k][2])) for k, s in it.items()]
    bild(F + brett() + figuren(skip={(4, 1)}), "/tmp/g1.png", (-0.9, -1.0, 0.55), kanten=False, zoom=1.5, ziel=(260, 0, 170))
    bild(F, "/tmp/g2.png", (0.7, -1.2, 0.35), zoom=1.3); bild(F, "/tmp/g3.png", (0.6, 1.3, 0.35), zoom=1.3); bild(F, "/tmp/g4.png", (0.01, 0.02, 1), zoom=1.2)
