import os, shutil, cadquery as cq
import teil1_schulter as t1, arm, hand, verkleidung as vk, huelle, gesamt as G, kin
from params import *
O = "/mnt/user-data/outputs/Brettspiel-Roboter_CAD"
if os.path.exists(O): shutil.rmtree(O)
os.makedirs(f"{O}/STEP"); os.makedirs(f"{O}/STL"); os.makedirs(f"{O}/Python"); os.makedirs(f"{O}/Bilder")
P = {
 "T1-1_Grundplatte": t1.grundplatte(), "T1-2_Wange_rechts": t1.wange(1), "T1-3_Wange_links": t1.wange(-1),
 "T1-4_Servohalter_Schulter": t1.servohalter(), "T1-5_GT2-Scheibe_40Z": t1.scheibe_klein()[0],
 "T2-1_Oberarm-Nabe_GT2-120Z": arm.oberarm_nabe(), "T2-2_Gelenkhalter_2x_Ellbogen_Handgelenk": arm.halter(0.0),
 "T3-1_Unterarm-Gabel_Hornseite": arm.unterarm_horn(), "T3-2_Unterarm-Gabel_Gegenlagerseite": arm.unterarm_idler(),
 "T4-1_Nickgabel_Hornseite": hand.nickgabel_horn(), "T4-2_Nickgabel_Gegenlagerseite": hand.nickgabel_idler(),
 "T4-3_Greiferkoerper_mit_festem_Finger": hand.greiferkoerper(), "T4-4_Greiferbacke_beweglich": hand.greiferbacke(),
 "T6-1_Oberarmschale_links": vk.oberarm_schale(-1), "T6-2_Oberarmschale_rechts": vk.oberarm_schale(1),
 "T6-3_Unterarmschale_links": vk.unterarm_schale(-1), "T6-4_Unterarmschale_rechts": vk.unterarm_schale(1),
 "T5-1_Schulterhaube": huelle.haube(), "T5-2_Wangendeckel_rechts": huelle.wangendeckel(1), "T5-3_Wangendeckel_links": huelle.wangendeckel(-1),
}
for k, v in P.items():
    s = v.val(); assert s.isValid(), k
    cq.exporters.export(s, f"{O}/STEP/{k}.step")
    cq.exporters.export(s, f"{O}/STL/{k}.stl", tolerance=0.02, angularTolerance=0.1)
    print(f"{k:45s} {s.Volume()/1000:6.1f} cm3")
# Rohre als Referenz
for k, (x0, x1) in {"R1_Alurohr_Oberarm": arm.TUBE1_X, "R2_Alurohr_Unterarm": arm.TUBE2_X}.items():
    cq.exporters.export(arm.rohr(0, x1-x0).val(), f"{O}/STEP/{k}_{x1-x0:.0f}mm.step")
# Baugruppe in Pose e4 (Bauer wird getragen)
carry = KING_H + 15 + 0.5*KING_H
pose = G.pose_from_target(*kin.target(4, 3, carry))
asm = cq.Assembly(name="Brettspiel-Roboter")
for n, s in G.assemble(*pose):
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(G.COL.get(n, "#3a3a3a"))
    asm.add(s, name=n, color=cq.Color(r, g, b))
for n, s, c in G.umgebung()[:2]:
    asm.add(s, name="Referenz_" + n, color=cq.Color(0.4, 0.42, 0.45))
asm.export(f"{O}/STEP/Gesamtbaugruppe.step")
for f in ("params.py","gt2.py","teil1_schulter.py","arm.py","hand.py","verkleidung.py","huelle.py","kin.py","gesamt.py","pruefung.py","momente.py","bild.py","render.py"):
    shutil.copy(f, f"{O}/Python/")
shutil.copy("servo.step", f"{O}/STEP/Referenz_STS3215_Servo.step")
for f in ("gesamt_senkrecht.png","gesamt_waagrecht.png","hand_nah.png"):
    if os.path.exists(f"out/{f}"): shutil.copy(f"out/{f}", f"{O}/Bilder/")
print("ok")
