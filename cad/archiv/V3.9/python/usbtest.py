import math, kabel as KB, gesamt as G, cadquery as cq
from params import *
def usb(pose):
    K = KB.kabel(pose)
    cam = [("L3",(37,0,38)),("L3",(30,0,36)),("L3",(24,0,31)),("L3",(14,0,29)),("L3",(8,16,26)),("L3",(5,30,14)),("L3",(0,34,4))]
    hin = [("L2b",(219-4,34,0)) if False else p for p in K["S6 Rollservo (Servokabel)"][-4:-1]]
    k7 = list(reversed(K["K7 Unterarm-Drehservo - Wandler"]))[1:]
    k6 = list(reversed(K["K6 Ellbogen A - Unterarm-Drehservo"]))[1:]
    k5 = list(reversed(K["K5 Ellbogen B - A"]))[1:]
    k4 = list(reversed(K["K4 Schulter - Ellbogen B"]))[1:]
    k2 = list(reversed(K["K2 Basis - Schulter vorne"]))[1:-3]
    a = math.radians(195)
    out = [("W",(-40,-22,-54)),("W",(60*math.cos(a),60*math.sin(a),-50)),("W",(80*math.cos(a),80*math.sin(a),-46))]
    return cam + hin + k7 + k6 + k5 + k4 + k2 + out
if __name__ == "__main__":
    P = KB.posen(); L = 0
    for p in P: L = max(L, KB.laenge(KB.punkte(p, usb(p))))
    print("USB max Laenge im Roboter", round(L), "mm")
    S7 = 0
    import kin
    carry = KING_H + 15 + 0.5*KING_H
    for tgt in [(4,3),(0,7),(7,0)]:
        pose = G.pose_from_target(*kin.target(*tgt, carry))
        items = dict(G.assemble(*pose))
        for nm, pts in (("USB", usb(pose)[:12]), ("S7", KB.kabel(pose)["S7 Greiferservo (Servokabel)"]), ("S6", KB.kabel(pose)["S6 Rollservo (Servokabel)"])):
            k = KB.rohr(KB.punkte(pose, pts), r=1.8 if nm=="USB" else KB.R_CABLE)
            hits = [(m, round(k.intersect(s).Volume(),1)) for m, s in items.items() if m.startswith(("kam","hand","servo_r","servo_g","ua_v","g_","rollfl","zinke","lager_n")) and k.intersect(s).Volume() > 0.5]
            print(tgt, nm, hits or "-", flush=True)
