import sys, math, json, base64
sys.path.insert(0, "/home/claude/cad")
import os; os.chdir("/home/claude/cad")
import numpy as np, cadquery as cq
from OCP.gp import gp_Trsf, gp_Pnt
from params import *
import gesamt as G, basis as B, teil1_schulter as t1, ellbogen as eb, hand3 as h3, greifer2 as g2, kamera as K, sts3032 as S, verkleidung as vk, schulter_gehaeuse as SG, kabel as KB, arm
P = G.parts(); I = gp_Trsf()
A1 = math.radians(45)
A2 = -A1
_, L1T, L2T, L2b, L3T, L4W = G.frames(0, A1, A2, 0, 0, 0)
L4 = G.T_tr(h3.X_ROLL, 0, 0)
mul = G.mul; tr = G.T_tr
def loc(l): return l.wrapped.Transformation() if isinstance(l, cq.Location) else l
def mat(t): return np.array([[t.Value(r, c) for c in range(1, 5)] for r in range(1, 4)])
geos = {}
def geo(key, shape, tol=0.12, ang=0.35):
    if key in geos: return key
    if hasattr(shape, "val"): shape = shape.val()
    V, F, n = [], [], 0
    for f in shape.Faces():
        try: v, t = f.tessellate(tol, ang)
        except Exception: continue
        V += [p.toTuple() for p in v]; F += [(a+n, b+n, c+n) for a, b, c in t]; n += len(v)
    V = np.array(V, float); lo, hi = V.min(0), V.max(0); sc = np.maximum(hi-lo, 1e-6)
    q = np.round((V-lo)/sc*65535).astype("<u2"); F = np.array(F).ravel()
    ix = F.astype("<u2") if n < 65536 else F.astype("<u4")
    geos[key] = dict(lo=lo.round(4).tolist(), sc=sc.round(4).tolist(), v=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(ix.tobytes()).decode(), w=2 if n < 65536 else 4)
    return key
items = {}
def item(id, g, T=I, kind="druck", name=None):
    items[id] = dict(g=g, m=mat(T).round(5).ravel().tolist(), k=kind, n=name or id); return id
# ---- Schrauben: Kopfauflage z=0, Kopf +z, Schaft -z
def zyl(d, z0, z1): return cq.Workplane("XY").workplane(offset=z0).circle(d/2).extrude(z1-z0)
def schraube(typ, d, L):
    k = f"{typ}{d}x{L}"
    if k in geos: return k
    if typ == "Z": s = zyl({3:5.5,2:3.8}[d], 0, d).cut(cq.Workplane("XY").workplane(offset=d*0.5).polygon(6, d*0.95).extrude(d)).union(zyl(d, -L, 0.1))
    if typ == "S": s = zyl(d, -L, -0.1).union(cq.Workplane("XY").circle(d).workplane(offset=-d*0.55).circle(d/2).loft()).cut(cq.Workplane("XY").workplane(offset=-d*0.35).polygon(6, d*0.75).extrude(d))
    if typ == "F": s = zyl(5.7, 0, 1.65).cut(cq.Workplane("XY").workplane(offset=0.7).polygon(6, 2.3).extrude(3)).union(zyl(d, -L, 0.1))
    if typ == "B": s = zyl(4.0, 0, 1.6).union(zyl(2.0, -L, 0.1))
    if typ == "G": s = zyl(d, -L, 0).cut(cq.Workplane("XY").workplane(offset=-2).polygon(6, 1.7).extrude(3))
    return geo(k, s, 0.08, 0.5)
def ztrsf(p, d):
    pl = cq.Plane(origin=tuple(p), normal=tuple(d)); return pl.location.wrapped.Transformation()
screwcount = 0
steps = []
class St:
    def __init__(s, sec, t, txt, view, keep=(), warn=None, focus=None): s.d = dict(sec=sec, t=t, txt=txt, view=view, keep=list(keep), new=[], bom=[], warn=warn, focus=focus); steps.append(s.d)
    def add(s, id, off, o=0, T=I):
        M = mat(T)[:, :3]; s.d["new"].append([id, (M @ np.array(off, float)).round(3).tolist(), o]); return s
    def scr(s, typ, d, L, pts, dirn, label, T=I, dist=35, o=5, bom=True):
        global screwcount
        g = schraube(typ, d, L)
        for p in pts:
            screwcount += 1; id = f"s{screwcount}"
            item(id, g, mul(T, ztrsf(p, dirn)), "schraube", label); s.add(id, np.array(dirn)*dist, o, T)
        if bom:
            for b in s.d["bom"]:
                if b[1] == label: b[0] += len(pts); break
            else: s.d["bom"].append([len(pts), label])
        return s
    def b(s, n, label): s.d["bom"].append([n, label]); return s
    def ids(s): return s.d["keep"] + [n[0] for n in s.d["new"]]
# ---- Teile
def part(id, name, kind="druck", T=I, key=None, shape=None): return item(id, geo(key or id, shape if shape is not None else P[id], *((0.3,0.5) if id in ("brett","brett2") else ())), T, kind, name)
part("basis","T0-1 Basis-Gehäuse"); part("basis_deckel","T0-2 Bodendeckel"); part("manschette","T0-3 Manschette (TPU)")
part("tt_unten","Drehteller, untere Platte","metall"); part("tt_oben","Drehteller, obere Platte","metall"); part("treiber","Servo-Treiber","elektronik"); part("treiberplatte","T0-5 Treiberplatte (neu)")
geo("servo", P["servo"], 0.25, 0.6)
def sv(id, n, T): item(id, "servo", loc(T), "servo", n)
sv("sv1","Servo 1 Basis (STS3215)", B.servo_trsf()); sv("sv2","Servo 2 Schulter vorne", t1.servo_to_world(SERVO2_XP)); sv("sv3","Servo 3 Schulter hinten", t1.servo_to_world())
sv("sv4","Servo A (ID 4)", mul(L1T, eb.servo_a_trsf(L1))); sv("sv5","Servo B (ID 5)", mul(L1T, eb.servo_b_trsf(L1)))
part("grundplatte","T1-1 Grundplatte"); part("wange_r","T1-2 Wange rechts"); part("wange_l","T1-3 Wange links")
part("servohalter","T1-4 Servohalter hinten"); part("servohalter2","T1-5 Servohalter vorne")
sk, H = t1.scheibe_klein(); geo("scheibe", sk)
item("sch1","scheibe",t1._pulley_trsf(),"druck","T1-6 GT2-Scheibe 40 Z"); item("sch2","scheibe",t1._pulley_trsf(SERVO2_XP),"druck","T1-6 GT2-Scheibe 40 Z")
l608 = cq.Workplane("XY").circle(11).circle(4).extrude(7).val(); geo("l608", l608)
Xs, Zs = SHOULDER
item("l1","l608",ztrsf((Xs,GAP/2,Zs),(0,1,0)),"metall","Lager 608"); item("l2","l608",ztrsf((Xs,-GAP/2,Zs),(0,-1,0)),"metall","Lager 608")
part("nabe","T2-1 Oberarm-Nabe",T=L1T); part("welle","Welle 8 h6 × 80","metall")
item("pass", geo("pass", cq.Workplane("XY").circle(7).circle(4).extrude(0.5)), ztrsf((Xs,-GAP/2,Zs),(0,1,0)),"metall","Passscheibe 8 × 14 × 0,5")
# Riemen 350 (Huelle um drei Scheiben)
ym = t1.Y_HORN - t1.BOSS_L - FLANGE_T
pc = [(Xs,Zs,pd(Z_BIG)/2),(SERVO_XP,SERVO_ZC,pd(Z_SMALL)/2),(SERVO2_XP,SERVO_ZC,pd(Z_SMALL)/2)]
from scipy.spatial import ConvexHull
def hull(o):
    q = np.array([(x+(r+o)*math.cos(a), z+(r+o)*math.sin(a)) for x,z,r in pc for a in np.linspace(0,2*math.pi,72,endpoint=False)]); return [tuple(q[i]) for i in ConvexHull(q).vertices]
rb = cq.Workplane("XZ").workplane(offset=-ym+0.5).polyline(hull(1.0)).close().extrude(BELT_W).cut(cq.Workplane("XZ").workplane(offset=-ym).polyline(hull(-0.3)).close().extrude(BELT_W+2))
part("riemen","Riemen GT2 350 × 10","gummi",shape=rb.val())
part("gehaeuse_r","T5-1 Schultergehäuse rechts"); part("gehaeuse_l","T5-2 Schultergehäuse links")
for i,n in (("kopf_l","T2-2 Ellbogenkopf links"),("kopf_r","T2-3 Ellbogenkopf rechts"),("oa_l","T6-1 Trägerschale links"),("oa_r","T6-2 Trägerschale rechts")): part(i,n,T=L1T)
part("scheibe_ea","T1-6 GT2-Scheibe 40 Z",T=L1T); part("scheibe_eb","T1-6 GT2-Scheibe 40 Z",T=L1T)
part("lager_el","Lager 608","metall",L1T); part("lager_er","Lager 608","metall",L1T)
pose = (0, A1, A2, 0, 0, 0); KA = KB.kabel(pose)
for k, pts in KA.items():
    s = k.split()[0]
    if s in ("K1","K2","K3","K4","K5","K6","K7","S5"): part(s, "Kabel "+k, "kabel", shape=KB.rohr(KB.punkte(pose, pts)))
# Hand
part("hand","T4-1 Handkörper (neu gedruckt)"); part("kam_halter","T4-9 Kamerahalter"); part("kamera","Kamera","elektronik"); part("lager_roll","Lager 6804","metall")
for i,n in (("rollflansch","T4-5 Rollflansch"),("g_basis","T4-3 Greifer-Basis"),("g_fuehrung","T4-4 Führungsgehäuse"),("ritzel","T4-6 Ritzel"),("zst_o","T4-7 Zahnstange"),("zst_u","T4-7 Zahnstange"),("finger_o","T4-8 Finger (TPU)"),("finger_u","T4-8 Finger (TPU)")): part(i,n,T=L4)
sk3 = S.solid(); big = cq.Workplane("XY").workplane(offset=S.BOSS_Z1).rect(80,80).extrude(20).val()
geo("sts", sk3.cut(big)); geo("horn", sk3.intersect(big))
TR = loc(h3.roll_trsf()); TG = mul(L4, loc(g2.greifer_servo_trsf()))
item("sv8","sts",TR,"servo","Servo 8 Rollen (STS3032)"); item("h8","horn",TR,"metall","Rundhorn STS3032")
item("sv9","sts",TG,"servo","Servo 9 Greifer (STS3032)"); item("h9","horn",TG,"metall","Rundhorn STS3032")
part("schiene","T1-7 Halterschiene hinten (neu)"); part("schiene2","T1-8 Halterschiene vorne (neu)")
items["servohalter"]["n"]="T1-4 Servohalter hinten (neu)"; items["servohalter2"]["n"]="T1-5 Servohalter vorne (neu)"
for i,n,k_,T_ in (("riemen_a","Riemen GT2 200 × 10 (links)","gummi",L1T),("riemen_b","Riemen GT2 320 × 10 (rechts)","gummi",L1T),("abd_l","T2-4 Riemenabdeckung links","druck",L1T),("abd_r","T2-5 Riemenabdeckung rechts","druck",L1T),
  ("welle_e","Welle 8 h6 × 80","metall",L2T),("ua_l","T3-1 Unterarm-Wange links","druck",L2T),("ua_r","T3-2 Unterarm-Wange rechts","druck",L2T),("uah_l","T6-3 Unterarmhaube links","druck",L2T),("uah_r","T6-4 Unterarmhaube rechts","druck",L2T),("lager","Lager 6806","metall",L2T),
  ("zapfen","T3-3a Drehzapfen (neu)","druck",L2b),("ua_v","T3-3b Unterarm vorne (neu)","druck",L2b),("wandler","Spannungswandler","elektronik",L2b),("verteiler","Verteiler","elektronik",L2b)): part(i,n,k_,T_)
part("stift","Stift 8 × 16","metall",mul(L2b,tr(L2,0,0))); part("zinke","T4-2 Lagerzinke","druck",L3T); part("lager_nick","Lager 608","metall",L3T)
sv("sv6","Servo 6 Unterarm (STS3215)",mul(L2T,eb.r4_trsf()))
TN=mul(L2b,loc(eb.p_trsf())); item("sv7","sts",TN,"servo","Servo 7 Nicken (STS3032)"); item("h7","horn",TN,"metall","Rundhorn STS3032")
item("sch8", geo("sch8", cq.Workplane("XY").circle(8).circle(4.2).extrude(1.6)), mul(L3T,ztrsf((0,eb.PIN_WALL[1],0),(0,1,0))),"metall","Scheibe 8 (ISO 7089)")
env={n_:(s_,c_) for n_,s_,c_ in G.umgebung()}
part("brett","Schachbrett","brett",shape=cq.Compound.makeCompound([env["brett_rahmen"][0],env["felder_hell"][0]])); part("brett2","Schachbrett, dunkle Felder","brett2",shape=env["felder_dunkel"][0])
part("anschlag_l","T0-4 Brettanschlag"); part("anschlag_r","T0-4 Brettanschlag (gespiegelt)")
HANDT={}
# ================= SCHRITTE
ZD = B.Z_DECK
a = St("Basis","Basisservo einsetzen",["Halte Servo 1 von unten an das Deck. Das Horn schaut durch die runde Öffnung nach oben.","Zieh die vier Senkschrauben von oben an.","Bau jetzt auch DC-Buchse, Sicherung, Schalter und Elko ein. Wie, steht in der Elektronik-Anleitung."],[1,-1,0.9])
a.add("basis",[0,0,0]).add("sv1",[0,0,-70],1).scr("S",2,6,[(x,y,ZD) for x,y in B.SERVO_M2],(0,0,1),"Senkschraube M2×6",dist=45)
b = St("Basis","Untere Drehtellerplatte",["Leg den Drehteller auf. Die untere Platte liegt um 45° gedreht, ihre Löcher zeigen nach vorne, links und rechts.","Dreh die obere Platte so, dass sie die Schraubenlöcher frei lässt.","Das vierte Loch hinten bleibt leer, darunter sitzt der Servo-Treiber."],[1,-1,1.1],a.ids())
b.add("tt_unten",[0,0,60]).add("tt_oben",[0,0,85],1).scr("F",3,6,[(x,y,ZD+1.5) for x,y in B.TT_LOWER],(0,0,1),"Flachkopfschraube M3×6 (ISO 7380)",dist=40)
c = St("Schulter","Lager und Wangen an die Grundplatte",["Press je ein 608 von innen in die Wangen, bis es am Bord anliegt.","Stell die Wangen auf die Grundplatte und schraub sie von unten fest."],[1,-1,-0.35])
c.add("grundplatte",[0,0,0]).add("wange_r",[0,0,55],1).add("wange_l",[0,0,55],1).add("l1",[0,-45,55],0).add("l2",[0,45,55],0)
cy = GAP/2+CHEEK_T/2
c.scr("Z",3,10,[(x,s*cy,M3_HEAD_CB) for x in t1.CHEEK_SCREWS_X for s in (1,-1)],(0,0,-1),"Zylinderschraube M3×10").b(2,"Lager 608")
zh = B.HORN_FACE_Z+16-3.5
d = St("Basis","Grundplatte auf das Basishorn",["Steck K2 an Servo 1 und führ es durch den Schlitz in der Grundplatte nach oben.","Setz die Grundplatte auf den Drehteller. Ihre Nabe reicht bis auf das Horn.","Schraub sie zwischen den Wangen von oben auf das Horn."],[1,-1,1.1],b.ids(),focus="grundplatte")
for i in c.ids(): d.add(i,[0,0,75],0)
d.scr("Z",3,16,[(7,0,zh),(-7,0,zh),(0,7,zh),(0,-7,zh)],(0,0,1),"Zylinderschraube M3×16",dist=70)
base2 = d.ids()
sc = St("Schulter","Halterschienen anschrauben",["Schraub die zwei Schienen mit Senkschrauben auf die Grundplatte. Sie sitzen in den vier vorhandenen Einsätzen.","Die lange Schiene kommt nach vorne. Die breite Seite zeigt nach oben.","Die Köpfe müssen bündig sein, sonst schleifen die Servos."],[1,-1,1.3],d.ids(),focus="grundplatte")
sc.add("schiene",[0,0,45],0).add("schiene2",[0,0,45],0).scr("S",3,8,[(xp+dx,t1.HOLDER_SLOT_Y,PLATE_T+t1.RAIL_H) for xp in (SERVO_XP,SERVO2_XP) for dx in t1.HOLDER_SLOTS_DX],(0,0,1),"Senkschraube M3×8 (ISO 10642)",dist=80)
base2 = sc.ids()
e = St("Basis","Obere Drehtellerplatte von unten",["Dreh die Grundplatte gerade zur Basis. Dann stehen die Löcher genau über den vier Rohren.","Steck je eine Schraube auf einen langen 2-mm-Inbus und führ sie von unten durch das Rohr.","Danach einmal ganz herumdrehen. Es darf nichts streifen."],[1,-1,-0.9],base2,focus="basis")
e.scr("F",3,6,[(x,y,-1.5) for x,y in B.TT_HOLES],(0,0,-1),"Flachkopfschraube M3×6 (ISO 7380)",dist=75)
zf = B.Z_FLOOR
f = St("Basis","Servo-Treiber und Bodendeckel",["Schraub den Treiber mit M2×12 und Muttern auf die Treiberplatte T0-5 und die Platte auf die vier Abstandshalter.","Steck K1 vom Treiber an Servo 1 und führ das USB-Kabel durch den Durchlass hinten.","Schließ den Deckel. Danach die Basis mit 3 Holzschrauben 4×20 durch die Laschen festschrauben, sonst kippt der Arm."],[1,-1,-0.7],e.ids(),focus="basis")
f.add("basis_deckel",[0,0,-60]).add("treiberplatte",[0,0,-45],1).add("treiber",[0,0,-30],1).add("K1",[0,0,-25],2)
f.scr("Z",3,6,[(x,y,zf+3+B.STANDOFF_H+B.ADP_T) for x,y in B.BOARD_HOLES],(0,0,1),"Zylinderschraube M3×6",dist=20)
f.scr("S",3,8,[(*B._polar(B.BOSS_R,w),zf) for w in B.BOSS_ANG],(0,0,-1),"Senkschraube M3×8 (ISO 10642)",dist=95).b(4,"Zylinderschraube M2×12 mit Mutter").b(3,"Holzschraube 4×20")
m = St("Schulter","Manschette aufziehen",["Zieh den TPU-Ring von oben über das Basisgehäuse, wie einen Gummiring.","Das geht nur jetzt. Mit Schultergehäuse kommst du nicht mehr darüber."],[1,-1,0.8],f.ids())
m.add("manschette",[0,0,120])
n = St("Schulter","Nabe, Riemen und Welle",["Leg zuerst den Riemen 350 um den großen Zahnkranz.","Setz die Nabe zwischen die Wangen. Die Passscheibe kommt auf die Zahnkranzseite (links) zwischen Nabe und Lager.","Schieb die Welle mittig durch beide Lager und klemm sie mit den zwei Gewindestiften."],[1,-1,0.6],m.ids(),focus="nabe")
n.add("nabe",[0,0,120],0).add("riemen",[0,0,120],0).add("pass",[0,0,120],1).add("welle",[0,-110,0],2)
n.scr("G",3,16,[(0,y,SHAFT_D/2+16) for y in (-8,12)],(0,0,1),"Gewindestift M3×16 (ISO 4027)",T=L1T,dist=45).b(1,"Riemen GT2 350 × 10")
yw = SERVO_FACE_Y-HOLDER_T
R2 = HORN_PCD/2/math.sqrt(2); hp = [(R2,R2),(-R2,R2),(R2,-R2),(-R2,-R2)]
o = St("Schulter","Schulterservos vorbereiten",["Das machst du zweimal auf dem Tisch, einmal je Halter.","Nimm die neuen Halter T1-4 und T1-5. Schraub den Servo mit der Hornseite an die Wand. Die Köpfe müssen bündig sitzen.","Setz die 40er-Scheibe auf das Horn und schraub sie fest."],[0.7,-1,0.5])
for s_,h_,p_,xp,vx in (("sv3","servohalter","sch1",SERVO_XP,-1),("sv2","servohalter2","sch2",SERVO2_XP,1)):
    o.add(h_,[0,0,0]).add(s_,[0,45,0],1).add(p_,[0,-45,0],3)
    xc = xp+SERVO_SHAFT_OFF
    o.scr("S",2,6,[(xc-x,yw,SERVO_ZC-y) for x,y in SERVO_MOUNT],(0,-1,0),"Senkschraube M2×6 (DIN 965)",dist=28,o=2)
    o.scr("Z",3,5,[(x,y,3.4) for x,y in hp],(0,0,1),"Zylinderschraube M3×5",T=t1._pulley_trsf(xp),dist=75,o=5)
q = St("Schulter","Halter aufschieben und Riemen spannen",["Leg den Riemen über beide kleinen Scheiben und schieb die Halter von hinten und vorne auf die Schienen.","Dreh die Gewindestifte von außen in die Halter. Sie schneiden sich ihr Gewinde und drücken gegen das Schienenende.","Dreh alle vier gleichmäßig weiter, bis der Riemen stramm ist. Höchstens 1,5 mm nach außen, sonst berührt der Halter das Gehäuse.","Steck K2 an den vorderen Servo und K3 zwischen beide Servos."],[0.8,-1,0.55],n.ids(),focus="nabe")
rear=[i for i in [x[0] for x in o.d["new"]]]
half=len(rear)//2
for i in rear[:half]: q.add(i,[-110,0,0],0)
for i in rear[half:]: q.add(i,[110,0,0],0)
for xp_,o_ in ((SERVO_XP,-1),(SERVO2_XP,1)):
    xa_=xp_+SERVO_SHAFT_OFF+o_*(SERVO_X/2+0.2+t1.LUG_T)
    q.scr("G",3,10,[(xa_+o_*1.6,y,t1.STIFT_Z) for y in t1.STIFT_Y],(o_,0,0),"Gewindestift M3×10 (ISO 4026)",dist=60,o=3)
q.add("K2",[0,60,0],4).add("K3",[0,60,0],4)
# Ellbogenkopf
XJ=L1; W=eb.W_OUT
r = St("Oberarm","Servos in die Kopfhälften",["Servo A kommt in die linke, Servo B in die rechte Hälfte. Die Hörner zeigen nach außen.","Senk die zwei Langlöcher nahe am Horn vorher außen mit einem 90°-Senker an und nimm dort Senkschrauben. Normale Köpfe stoßen an die Riemenscheibe.","Zieh die zwei Schrauben nahe am Horn nur so fest, dass der Servo sich noch schieben lässt. Später kommst du nicht mehr heran. Die zwei anderen bleiben locker.","Schraub die 40er-Scheiben auf die Hörner und press die 608 von außen ein."],[0.5,-1,0.7])
r.add("kopf_l",[0,-25,0],0,L1T).add("kopf_r",[0,25,0],0,L1T).add("sv4",[0,18,0],1,L1T).add("sv5",[0,-18,0],1,L1T)
r.add("scheibe_ea",[0,-70,0],3,L1T).add("scheibe_eb",[0,70,0],3,L1T).add("lager_el",[0,-60,0],2,L1T).add("lager_er",[0,60,0],2,L1T)
for s_,xs in ((-1,eb.XA),(1,eb.XB)):
    r.scr("S",2,6,[(XJ+xs+x-SERVO_SHAFT_OFF,s_*W,y) for x,y in SERVO_MOUNT if x>0],(0,s_,0),"Senkschraube M2×6 (DIN 965), die zwei nahe am Horn",T=L1T,dist=45,o=2)
    r.scr("Z",2,6,[(XJ+xs+x-SERVO_SHAFT_OFF,s_*W,y) for x,y in SERVO_MOUNT if x<0],(0,s_,0),"Zylinderschraube M2×6, die zwei weiter weg vom Horn",T=L1T,dist=45,o=2)
    r.scr("Z",3,5,[(XJ+xs+x,s_*(HORN_FACE-SERVO_CASE_TOP+eb.W_IN+3.4),y) for x,y in hp],(0,s_,0),"Zylinderschraube M3×5",T=L1T,dist=100,o=5)
r.b(2,"Lager 608")
u = St("Oberarm","Kopfhälften verschrauben",["Leg vorher K5 zwischen Servo B und A ein. K4 bleibt hinten lose, K6 geht oben vorne heraus.","Setz die Hälften zusammen und schraub sie von rechts fest: vorne die zwei langen, hinten die zwei kurzen Schrauben."],[0.5,1,0.7])
for i in r.ids(): u.add(i,items[i].get("_",[0,0,0]),0)
right={"kopf_r","sv5","scheibe_eb","lager_er"}
for x in u.d["new"]:
    m_=np.array(items[x[0]]["m"]).reshape(3,4)[:,3]
    side = 1 if (x[0] in right or (x[0].startswith("s") and x[0][1:].isdigit() and m_[1]>0)) else -1
    x[1]=[0,30.0*side,0]
u.add("K5",[0,0,0],0)
pts=[(XJ-30.0,0.0),(XJ+eb.XA-SERVO_SHAFT_OFF-SERVO_X/2-4.9,0.0),(XJ-165.0,8.0),(XJ-165.0,-8.0)]
u.scr("Z",3,25,[(x,W-M3_HEAD_CB,z) for x,z in pts[:2]],(0,1,0),"Zylinderschraube M3×25",T=L1T,dist=60).scr("Z",3,16,[(x,12.5-M3_HEAD_CB,z) for x,z in pts[2:]],(0,1,0),"Zylinderschraube M3×16",T=L1T,dist=60)
v = St("Oberarm","Nabe und Kopf verbinden",["Führ K4 vom hinteren Schulterservo mit einer Schlaufe in die Nabe und weiter bis Servo B.","Setz die Trägerschalen von beiden Seiten auf Nabe und Ellbogenkopf.","Schraub sie an den Enden seitlich fest und dann durch die Rippen zusammen.","Verkleb die Schalen erst nach dem Funktionstest, sonst kommst du nicht mehr an die Kabel."],[0.3,-1,0.5],q.ids(),focus="oa_l")
for i in u.ids(): v.add(i,[60,0,0],0,L1T)
v.add("K4",[0,45,0],1).add("oa_l",[0,-55,0],2,L1T).add("oa_r",[0,55,0],2,L1T)
for s_ in (-1,1): v.scr("Z",3,8,[(x,s_*(vk.Y1-M3_HEAD_CB),z) for x in vk.OA_ANSCHLUSS for z in (7,-7)],(0,s_,0),"Zylinderschraube M3×8",T=L1T,dist=80)
v.scr("Z",3,16,[(x,-10.0,z) for x in vk.OA_R for z in (11.5,-11.5)],(0,-1,0),"Zylinderschraube M3×16",T=L1T,dist=90,o=6)
w = St("Schulter","Schultergehäuse schließen",["Schieb erst die rechte Hälfte seitlich auf und schraub sie an.","Setz dann die linke Hälfte so auf, dass ihr Falz in die rechte greift."],[1,-1,0.6],v.ids(),focus="gehaeuse_l")
w.add("gehaeuse_r",[0,90,0],0).add("gehaeuse_l",[0,-90,0],2)
yo=SG.Y_OUT
for s_,oo in ((1,1),(-1,3)): w.scr("S",3,8,[(x,s_*yo,z) for x,z in t1.COVER_PTS],(0,s_,0),"Senkschraube M3×8 (ISO 10642)",dist=130,o=oo)
# Hand
ez=[(x,y,S.EAR_Z1) for x,y in S.EAR_HOLES]
h = St("Hand","Rollservo in den Handkörper",["Nimm den neu gedruckten Handkörper T4-1.","Schieb den Servo seitlich hinein, bis die Laschen vorne aufliegen, und steck danach das Kabel an.","Zieh erst die vier Blechschrauben an, dann drück das Horn auf und zieh die Mittelschraube an."],[1,1,0.6])
h.add("hand",[0,0,0]).add("sv8",[0,60,0],1).scr("B",2,9.5,[(x-0,y,z) for x,y,z in ez],(0,0,1),"Blechschraube ST2,2×9,5",T=TR,dist=45,o=2).add("h8",[60,0,0],4).b(1,"Hornschraube M2,3×5 (beim Horn)")
j = St("Hand","Lager 6804 und Rollflansch",["Press das 6804 von vorne in den Ring.","Steck den Rollflansch durch das Lager auf das Horn und schraub ihn von vorne durch die zwei tiefen Löcher fest."],[1,-0.7,0.5],h.ids())
j.add("lager_roll",[40,0,0],0).add("rollflansch",[80,0,0],1).scr("Z",2,6,[(4-M2_HEAD_CB,0,z) for z in (S.HORN_HOLE_R,-S.HORN_HOLE_R)],(1,0,0),"Zylinderschraube M2×6",T=L4,dist=110,o=3)
k = St("Hand","Greifer-Basis an den Flansch",["Schraub die Basis jetzt an, bevor der Servo hineinkommt. Er verdeckt danach beide Schrauben."],[1,-0.7,0.5],j.ids())
k.add("g_basis",[50,0,0],0).scr("Z",3,8,[(g2.GS_BOT-0.2-M3_HEAD_CB,y,0) for y in (6,-6)],(1,0,0),"Zylinderschraube M3×8",T=L4,dist=70)
l = St("Hand","Greiferservo und Führungsgehäuse",["Zieh das Kabel ab, schieb den Servo in die Basis und steck das Kabel wieder an. Mit Stecker passt er nicht durch.","Setz das Führungsgehäuse auf die Laschen und zieh alle vier Blechschrauben von vorne durch die Öffnungen an."],[1,-0.7,0.6],k.ids())
l.add("sv9",[60,0,0],0).add("g_fuehrung",[95,0,0],1).scr("B",2,9.5,[(x,y,S.EAR_Z1+2.0) for x,y in S.EAR_HOLES],(0,0,1),"Blechschraube ST2,2×9,5",T=TG,dist=115,o=3)
q2 = St("Hand","Horn, Ritzel, Zahnstangen, Finger",["Schieb das Horn seitlich in das Gehäuse, drück es auf und zieh die Mittelschraube an.","Schieb das Ritzel nach und schraub es durch die Vorderwand auf das Horn.","Schieb die Zahnstangen ein, beide gleich weit, und steck die Finger auf."],[1,-0.7,0.6],l.ids())
q2.add("h9",[0,0,55],0).add("ritzel",[0,0,70],1).add("zst_o",[0,60,0],3).add("zst_u",[0,-60,0],3).add("finger_o",[45,60,0],4).add("finger_u",[45,-60,0],4)
gt = gp_Trsf(); gt.SetRotation(__import__("OCP.gp",fromlist=["gp_Ax1"]).gp_Ax1(gp_Pnt(0,0,0),__import__("OCP.gp",fromlist=["gp_Dir"]).gp_Dir(1,0,0)),-math.radians(g2.hub_deg(g2.G_POSE)))
q2.scr("Z",2,8,[(g2.X_P1-M2_HEAD_CB,y,0) for y,_ in S.HORN_HOLES],(1,0,0),"Zylinderschraube M2×8",T=mul(L4,gt),dist=60,o=2).b(1,"Hornschraube M2,3×5 (beim Horn)")
z = St("Hand","Kamera montieren",["Schraub die Kameraplatine mit vier Schrauben und Muttern an den Halter.","Schraub den Halter auf das Dach des Handkörpers.","Leg die fertige Hand beiseite."],[1,-0.8,0.7],q2.ids(),focus="kam_halter")
KT=K._tilt(); pz=K.PITCHES[0]/2; xk=K.X_PLATE+K.STANDOFF+K.BOARD_T
z.add("kam_halter",[0,0,50],0).add("kamera",[45,0,50],1).scr("Z",2,12,[(xk,sy*pz,K.Z_CAM+sz*pz) for sy in (1,-1) for sz in (1,-1)],(1,0,0),"Zylinderschraube M2×12 mit Mutter",T=KT,dist=75,o=2).scr("Z",3,8,[(x,y,K.Z_TOP+K.PLATE_T) for x,y in K.INSERTS],(0,0,1),"Zylinderschraube M3×8",dist=90,o=4)

# ================= UNTERARM
aa=St("Unterarm","Servo 6 und Lager in die linke Wange",["Leg Servo 6 in die linke Hälfte. Das Horn zeigt nach vorne.","Zieh die zwei M2-Schrauben dieser Hälfte an und steck K6 ein. K7 kommt später.","Drück das Lager 6806 in seinen Sitz."],[0.5,1,0.6])
aa.add("ua_l",[0,0,0]).add("sv6",[0,60,0],1,L2T).add("lager",[0,60,0],1,L2T)
m6=[(ys,SERVO_SHAFT_OFF-xs) for xs,ys in SERVO_MOUNT]
aa.scr("Z",2,4,[(eb.X4_PLATE-M2_HEAD_CB,y,z_) for y,z_ in m6 if y<0],(1,0,0),"Zylinderschraube M2×4 (dem Servo beiliegend)",T=L2T,dist=80,o=3)
ab=St("Unterarm","Welle, Riemen und beide Wangen",["Schieb die Welle mittig durch die beiden Lager im Ellbogen.","Häng die Riemen auf die kleinen Scheiben: links den kurzen (200), rechts den langen (320).","Leg jeden Riemen um die große Scheibe der Wange und setz die Wangen von links und rechts auf die Welle.","Verschraub die Hälften. Durch das Lager ziehst du dann die letzten zwei M2-Schrauben von Servo 6 an."],[0.6,-1,0.7],w.ids(),focus="kopf_l")
ab.add("welle_e",[0,-130,0],0,L2T).add("riemen_a",[0,-35,0],1,L1T).add("riemen_b",[0,35,0],1,L1T)
for i_ in aa.ids(): ab.add(i_,[0,-80,0],2,L2T)
ab.add("ua_r",[0,80,0],2,L2T).add("K6",[0,0,0],0)
co=eb.CHEEK_OUT
ab.scr("Z",3,45,[(x,-co+M3_HEAD_CB,z_) for x,z_ in eb.JOINT_CB],(0,-1,0),"Zylinderschraube M3×45",T=L2T,dist=110,o=5)
ab.scr("Z",3,16,[(x,-9.7,z_) for x,z_ in eb.JOINT_TUBE],(0,-1,0),"Zylinderschraube M3×16",T=L2T,dist=110,o=5)
ab.scr("Z",2,4,[(eb.X4_PLATE-M2_HEAD_CB,y,z_) for y,z_ in m6 if y>0],(1,0,0),"Zylinderschraube M2×4 (dem Servo beiliegend)",T=L2T,dist=80,o=7)
ab.b(1,"Riemen GT2 200 × 10").b(1,"Riemen GT2 320 × 10")
ab.d["warn"]="Vorher prüfen: Hast du T3-1 und T3-2 schon gedruckt, bohr die Wellenlöcher von Hand 2 mm tiefer (8-mm-Bohrer, insgesamt bis 2,9 mm vor die Außenseite). Sie waren für die 80er-Welle zu flach. Die neuen Dateien sind korrigiert."
ac=St("Unterarm","Riemen spannen, Abdeckungen drauf",["Schieb die Ellbogenservos in den Langlöchern nach hinten, bis die Riemen stramm sind.","Zieh jetzt die zwei M2-Schrauben je Servo fest, die weiter weg vom Horn sitzen.","Setz die Riemenabdeckungen von außen auf."],[0.3,-1,0.6],ab.ids(),focus="abd_l")
ac.add("abd_l",[0,-50,0],0,L1T).add("abd_r",[0,50,0],0,L1T)
for s_ in (-1,1): ac.scr("B",2,16,[(x,s_*(eb.COV_OUT+1.0),0) for x in eb.COVER_X(L1,s_)],(0,s_,0),"Blechschraube ST2,2×16",T=L1T,dist=90,o=2)
ad=St("Unterarm","Drehzapfen einsetzen",["Setz vier Gewindeeinsätze in den vorderen Rand des Zapfens.","Servo 6 steht auf 2048. Schieb den Zapfen von vorne durch das Lager, bis er am Horn anliegt.","Schraub ihn von vorne durch die vier tiefen Löcher fest."],[1,-0.8,0.5],ac.ids(),focus="zapfen")
ad.add("zapfen",[70,0,0],0,L2b).scr("Z",3,6,[(eb.X4_HORN+3.4,a_*R2,b_*R2) for a_ in (1,-1) for b_ in (1,-1)],(1,0,0),"Zylinderschraube M3×6",T=L2b,dist=130,o=2).b(4,"Gewindeeinsatz M3")
ae=St("Unterarm","Unterarm-Vorderteil bestücken",["Press den Stift von außen in die Wand, bis er innen bündig ist.","Zieh das Kabel von Servo 7 ab, schieb den Servo ein und steck es wieder an. Führ es im Kanal unten zurück ins Rohr.","Zieh die vier Blechschrauben an, dann Horn und Mittelschraube.","Schieb Wandler und Verteiler mit angelötetem K7 von hinten hinein und fädel den Stecker von K7 durch das Fenster hinaus. Miss vorher 5 V am Ausgang, die kleinen Servos vertragen keine 12 V."],[0.6,-1,0.6])
ae.add("ua_v",[0,0,0]).add("stift",[0,45,0],0,L2b).add("sv7",[0,-55,0],1,L2b).add("S5",[0,0,0],1).add("wandler",[-60,0,0],3,L2b).add("verteiler",[-60,0,0],3,L2b)
ae.scr("B",2,9.5,ez,(0,0,1),"Blechschraube ST2,2×9,5",T=TN,dist=45,o=2).add("h7",[0,-70,0],4,L2b).b(1,"Hornschraube M2,3×5 (beim Horn)")
af=St("Unterarm","Vorderteil auf den Zapfen",["Der Stecker von K7 schaut aus dem Fenster. Leg das Kabel mit einer Schlaufe um das Gelenk.","Schieb das Vorderteil auf den Zapfen, bis es am Bund anliegt. Das Fenster zeigt nach rechts.","Schraub es rundum mit vier Flachkopfschrauben fest."],[0.8,-1,0.6],ad.ids(),focus="ua_v")
for i_ in ae.ids(): af.add(i_,[70,0,0],0,L2b)
af.add("K7",[0,30,0],1)
for yy,zz in ((0,1),(0,-1),(1,0),(-1,0)): af.scr("F",3,8,[(eb.STUB_SX,19*yy,19*zz)],(0,yy,zz),"Flachkopfschraube M3×8 (ISO 7380)",T=L2b,dist=45,o=2)
ag=St("Unterarm","Unterarmhauben aufsetzen",["Fädel den Stecker von K7 durch das runde Loch der rechten Haube und steck ihn in Servo 6.","Setz die beiden Hauben von links und rechts auf.","Bohr die vier Schraublöcher in den Wangen durch die Haube mit 1,8 mm vor. Hinten kommen die kurzen, in der Mitte die langen Blechschrauben hinein.","Das vorderste Loch bleibt leer, dahinter ist kein Material."],[0.4,-1,0.6],af.ids(),focus="uah_l")
ag.d["warn"]="Hast du T6-3 und T6-4 schon gedruckt: Kneif die dünne hintere Stirnwand zwischen den Schlitzen heraus. Sie hakt sonst hinter den Wangen. Die neuen Dateien sind korrigiert."
ag.add("uah_l",[0,-60,0],0,L2T).add("uah_r",[0,60,0],0,L2T)
for s_ in (-1,1):
    ag.scr("B",2,6.5,[(88.7,s_*45.2,30.0)],(0,s_,0),"Blechschraube ST2,2×6,5",T=L2T,dist=100,o=2); ag.scr("B",2,16,[(128.0,s_*29.0,12.0)],(0,s_,0),"Blechschraube ST2,2×16",T=L2T,dist=110,o=2)
# Hand im Arm: eigene Kopien
def kopie(i_):
    k2="w_"+i_; it=dict(items[i_]); m_=np.vstack([np.array(it["m"]).reshape(3,4),[0,0,0,1]]); M_=np.vstack([mat(L3T),[0,0,0,1]]); it["m"]=(M_@m_)[:3].round(5).ravel().tolist(); items[k2]=it; globals().get("TT",{}).__setitem__(k2, mul(L3T, globals()["TT"][i_])) if "TT" in globals() else None; return k2
ah=St("Hand","Hand an den Unterarm",["Setz die fertige Hand von links an, sodass die Zinke auf dem Horn von Servo 7 liegt, und schraub sie an.","Steck die Scheibe auf den Stift, press das 608 in die Lagerzinke und schieb sie von rechts auf.","Schraub die Zinke am Handkörper fest und schließ alle drei Servokabel am Verteiler an. Der Greifer nimmt das 12 cm lange Kabel am Verteiler.","Beweg das Handgelenk von Hand und prüf, dass kein Kabel spannt."],[0.7,-1,0.6],ag.ids(),focus="ua_v")
for i_ in z.ids(): ah.add(kopie(i_),[0,-70,0],0,L3T)
ah.scr("Z",2,6,[(x,h3.HORN_PRONG[0]+M2_HEAD_CB,0) for x,_ in S.HORN_HOLES],(0,-1,0),"Zylinderschraube M2×6",T=L3T,dist=110,o=2)
ah.add("sch8",[0,35,0],3,L3T).add("zinke",[0,60,0],4,L3T).add("lager_nick",[0,45,0],4,L3T).scr("Z",3,10,[(x,h3.PIN_PRONG[1]-2.0,z_) for x,z_ in h3.CB_SCREWS],(0,1,0),"Zylinderschraube M3×10",T=L3T,dist=100,o=6)
ah.b(1,"Scheibe 8 (ISO 7089)").b(1,"Lager 608")
ai=St("Brett","Brett ausrichten und Anschläge setzen",["Stell den Arm in Ruhestellung und leg das Brett so hin, dass die erste Felderreihe 120 mm vor der Drehachse der Basis beginnt.","Schieb die Anschläge an die zwei Ecken auf der Roboterseite und schraub sie auf die Holzplatte. Einer ist gespiegelt gedruckt.","Teste danach zuerst jeden Servo einzeln und langsam, mit der Hand am Netzschalter."],[-0.9,-1,1.1],ah.ids(),focus="w_finger_o")
ai.add("brett",[60,0,0],0).add("brett2",[60,0,0],0).add("anschlag_l",[0,0,70],2).add("anschlag_r",[0,0,70],2).b(6,"Senk-Holzschraube 4×16")
steps[:]=[x.d for x in (a,b,c,d,sc,e,f,m,n,o,q,r,u,v,w,aa,ab,ac,ad,ae,af,ag,h,j,k,l,q2,z,ah,ai)]
for it in items.values(): it["s"]=1 if it["k"]=="schraube" else 0
json.dump(dict(geos=geos,items=items,steps=steps),open("/home/claude/anl/site/modell.json","w"),ensure_ascii=False,separators=(",",":"))
print(len(items),"Teile",len(steps),"Schritte",os.path.getsize("/home/claude/anl/site/modell.json")/1e6,"MB")
# Pruefung: Schrauben gegen Teile (Schaft in Bohrung) – grobe Kontrolle ueber Kopfauflage
tot={}
for s in steps:
    print(s["sec"],"|",s["t"],s["bom"])
