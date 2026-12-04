"""Exportiert die in V3.5 geaenderten/neuen Teile in Baugruppenlage (Pose e4 tragen) als einzelne STEP-Dateien fuer Fusion."""
import os, re, cadquery as cq, gesamt as G, kin, kabel as KB, baugruppe_namen as BN
from params import *
O = "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/Fusion_V3.5"
os.makedirs(O, exist_ok=True)
carry = KING_H + 15 + 0.5*KING_H
pose = G.pose_from_target(*kin.target(4, 3, carry))
items = dict(G.assemble(*pose))
neu = ["abd_l","abd_r","basis","basis_deckel","tt_unten","tt_oben","servo_basis","treiber","grundplatte","nabe","kopf_l","kopf_r","uah_l","uah_r","ua_v","wandler","verteiler","hand","kam_halter","kamera","ua_l","haube","abdeckung_v","rollflansch","anschlag_l","anschlag_r"]
for k in neu:
    cq.exporters.export(items[k], f"{O}/{BN.NAMEN.get(k, k)}.step")
for n, s in KB.koerper(pose):
    cq.exporters.export(s, f"{O}/Kabel_{re.sub(r'[^A-Za-z0-9]+', '_', n).strip('_')}.step")
print("ok", len(os.listdir(O)))
