import os, shutil, cadquery as cq, matplotlib.colors as mc
import greifer2 as g2, teil1_schulter as t1, arm, verkleidung as vk, huelle, gesamt as G, kin, ellbogen as eb, hand3 as h3
from params import *
O = "/mnt/user-data/outputs/Brettspiel-Roboter_CAD"
readme = open(f"{O}/README.md").read() if os.path.exists(f"{O}/README.md") else None
if os.path.exists(O): shutil.rmtree(O)
for d in ("STEP", "STL", "Python", "Bilder"): os.makedirs(f"{O}/{d}")
import basis as BA
P = {
 "T0-0_Passungstest_zuerst_drucken": __import__("passtest").passtest(),
 "T0-1_Basis-Gehaeuse_kopfueber_drucken": BA.gehaeuse(), "T0-2_Basis-Bodendeckel": BA.deckel(), "T0-3_Manschette_TPU95A": BA.manschette(), "T0-4_Brettanschlag_2x_gespiegelt": BA.brettanschlag(1), "T0-5_Treiberplatte": BA.treiberplatte(),
 "T1-1_Grundplatte": t1.grundplatte(), "T1-2_Wange_rechts": t1.wange(1), "T1-3_Wange_links": t1.wange(-1),
 "T1-4_Servohalter_Schulter_hinten": t1.servohalter(), "T1-5_Servohalter_Schulter_vorne": t1.servohalter(SERVO2_XP, vorne=True),
 "T1-6_GT2-Scheibe_40Z_4x_Schulter_und_Ellbogen": t1.scheibe_klein()[0],
 "T2-1_Oberarm-Nabe_GT2-120Z": arm.oberarm_nabe(), "T2-2_Ellbogenkopf_links_mit_Rohraufnahme": eb.ellbogenkopf(0.0, "l"), "T2-3_Ellbogenkopf_rechts": eb.ellbogenkopf(0.0, "r"),
 "T2-4_Riemenabdeckung_links": eb.riemenabdeckung(0.0, -1), "T2-5_Riemenabdeckung_rechts": eb.riemenabdeckung(0.0, 1),
 "T3-1_Unterarm_links_Wange_mit_GT2-60Z": eb.unterarm_links(), "T3-2_Unterarm_rechts_Wange_mit_GT2-60Z": eb.unterarm_rechts(),
 "T3-3a_Unterarm_Drehzapfen": eb.drehzapfen(), "T3-3b_Unterarm_vorne": eb.unterarm_vorne(),
 "T1-7_Halterschiene_hinten": t1.halterschiene(), "T1-8_Halterschiene_vorne": t1.halterschiene(SERVO2_XP),
 "T4-1_Handkoerper": h3.hand_koerper(), "T4-2_Hand_Lagerzinke": h3.hand_lagerzinke(),
 "T4-5_Rollflansch": h3.rollflansch(),
 "T4-9_Kamerahalter": __import__("kamera").kamera_halter(),
 "T4-3_Greifer-Basis": g2.greifer_basis(), "T4-4_Greifer-Fuehrungsgehaeuse": g2.greifer_fuehrung(),
 "T4-6_Ritzel_m1_z24": cq.Workplane().add(g2.ritzel().val()), "T4-7_Zahnstange_2x": g2.zahnstange(g2.G_MIN),
 "T4-8_Fin-Ray-Finger_TPU95A_2x": g2.finger(g2.G_MIN),
 "T5-1_Schultergehaeuse_rechts": __import__("schulter_gehaeuse").halbschale(1), "T5-2_Schultergehaeuse_links": __import__("schulter_gehaeuse").halbschale(-1),
 "T6-1_Oberarm-Traegerschale_links": vk.oberarm_schale(-1), "T6-2_Oberarm-Traegerschale_rechts": vk.oberarm_schale(1),
 "T6-3_Unterarmhaube_links": eb.unterarm_haube(-1), "T6-4_Unterarmhaube_rechts": eb.unterarm_haube(1),
}
for k, v in P.items():
    s = v.val(); assert s.isValid(), k
    cq.exporters.export(s, f"{O}/STEP/{k}.step")
    cq.exporters.export(s, f"{O}/STL/{k}.stl", tolerance=0.02, angularTolerance=0.1)
    print(f"{k:45s} {s.Volume()/1000:6.1f} cm3", flush=True)

for f in ("params.py","basis.py","kabel.py","stecker.py","gt2.py","teil1_schulter.py","arm.py","ellbogen.py","hand3.py","kamera.py","kamtest.py","usbtest.py","passtest.py","teilcheck.py","duenn.py","greifer2.py","sts3032.py","verkleidung.py","huelle.py",
          "riemen.py","kin.py","druckcheck.py","druck_lage.py","stuetz.py","export_fusion.py","baugruppe_namen.py","gesamt.py","pruefung.py","momente.py","bild.py","render.py","export_alle.py","baugruppe.py"):
    shutil.copy(f, f"{O}/Python/")
shutil.copy("servo.step", f"{O}/STEP/Referenz_STS3215_Servo.step")
cq.exporters.export(cq.Workplane().add(__import__("sts3032").solid()), f"{O}/STEP/Referenz_STS3032_Platzhalter.step")
for f in os.listdir("out"):
    if f.endswith(".png"): shutil.copy(f"out/{f}", f"{O}/Bilder/")
if readme: open(f"{O}/README.md", "w").write(readme)
print("ok")
