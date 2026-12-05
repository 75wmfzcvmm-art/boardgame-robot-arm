"""V3.6: Gelenkige Fusion-Baugruppe. Exportiert alle Teile in Pose e4 (tragen), sortiert nach Gliedern, plus Gelenkachsen (gelenke.json)."""
import os, re, json, shutil, cadquery as cq, gesamt as G, kin, kabel as KB, baugruppe_namen as BN, hand3 as h3
from params import *
from OCP.gp import gp_Pnt, gp_Dir
O = "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/Fusion_V3.6_beweglich"
shutil.rmtree(O, ignore_errors=True); os.makedirs(O)
GRUPPEN = {
 "G0_Basis_fest": ["basis","basis_deckel","tt_unten","servo_basis","treiber","manschette","anschlag_l","anschlag_r"],
 "G1_Schulter_drehend": ["grundplatte","wange_r","wange_l","servohalter","servohalter2","scheibe40","scheibe40_2","welle","haube","deckel_r","deckel_l","abdeckung_v","tt_oben","servo_schulter","servo_schulter2"],
 "G2_Oberarm": ["nabe","kopf_l","kopf_r","scheibe_ea","scheibe_eb","lager_el","lager_er","riemen_a","riemen_b","abd_l","abd_r","oa_l","oa_r","servo_ellbogen","servo_ellbogen2"],
 "G3_Unterarm": ["ua_l","ua_r","welle_e","uah_l","uah_r","servo_unterarm","lager"],
 "G4_Unterarm_vorne": ["ua_v","wandler","verteiler","servo_nicken","stift"],
 "G5_Hand": ["hand","zinke","lager_roll","lager_nick","kam_halter","kamera","servo_rollen"],
 "G6_Greifer": ["g_basis","g_fuehrung","ritzel","zst_o","zst_u","finger_o","finger_u","rollflansch","servo_greifer"],
}
carry = KING_H + 15 + 0.5*KING_H
pose = G.pose_from_target(*kin.target(4, 3, carry))
items = dict(G.assemble(*pose))
alle = sum(GRUPPEN.values(), [])
assert set(alle) == set(items), (set(items) - set(alle), set(alle) - set(items))
for g, ks in GRUPPEN.items():
    os.makedirs(f"{O}/{g}")
    for k in ks: cq.exporters.export(items[k], f"{O}/{g}/{BN.NAMEN.get(k, k)}.step")
os.makedirs(f"{O}/Kabel_nur_Pose_e4")
for n, s in KB.koerper(pose):
    cq.exporters.export(s, f"{O}/Kabel_nur_Pose_e4/Kabel_{re.sub(r'[^A-Za-z0-9]+', '_', n).strip('_')}.step")
B, L1T, L2T, L2bT, L3T, L4T = G.frames(*pose)
def P(T, x, y, z): p = gp_Pnt(x, y, z).Transformed(T); return [p.X()/10, p.Y()/10, p.Z()/10]   # cm
def D(T, x, y, z): d = gp_Dir(x, y, z).Transformed(T); return [d.X(), d.Y(), d.Z()]
from gesamt import mul, T_tr
J = [
 ("J1_Basis_Drehen", "G0_Basis_fest", "G1_Schulter_drehend", [0, 0, 0], [0, 0, 1]),
 ("J2_Schulter", "G1_Schulter_drehend", "G2_Oberarm", P(B, SHOULDER[0], 0, SHOULDER[1]), D(B, 0, 1, 0)),
 ("J3_Ellbogen", "G2_Oberarm", "G3_Unterarm", P(L1T, L1, ARM_YOFF, 0), D(L1T, 0, 1, 0)),
 ("J4_Unterarm_Drehen", "G3_Unterarm", "G4_Unterarm_vorne", P(L2T, 0, 0, 0), D(L2T, 1, 0, 0)),
 ("J5_Nicken", "G4_Unterarm_vorne", "G5_Hand", P(L2bT, L2, 0, 0), D(L2bT, 0, 1, 0)),
 ("J6_Rollen", "G5_Hand", "G6_Greifer", P(L3T, h3.X_ROLL, 0, 0), D(L3T, 1, 0, 0)),
]
json.dump({"pose_rad": list(pose), "gelenke": [dict(name=a, von=b, zu=c, punkt_cm=p, achse=d) for a, b, c, p, d in J]},
          open(f"{O}/gelenke.json", "w"), indent=1)
for j in J: print(j)
print("Teile", len(alle))
