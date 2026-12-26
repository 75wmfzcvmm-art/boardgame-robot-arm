import cadquery as cq, matplotlib.colors as mc, gesamt as G, kin
from params import *
NAMEN = {"manschette":"T0-3_Manschette_TPU95A","wandler":"E-1_Wandler_12V-6V_Pololu_D36V50F6_Platzhalter","verteiler":"E-2_Verteiler_STS3032_Platzhalter","treiberplatte":"T0-5_Treiberplatte","treiber":"E-3_Servo-Treiber_Platzhalter","basis":"T0-1_Basis-Gehaeuse","basis_deckel":"T0-2_Basis-Bodendeckel","tt_unten":"N-1a_Drehteller_unten_Platzhalter","tt_oben":"N-1b_Drehteller_oben_Platzhalter","servo_basis":"Servo_1_Basis_STS3215","grundplatte":"T1-1_Grundplatte","wange_r":"T1-2_Wange_rechts","wange_l":"T1-3_Wange_links",
 "servohalter":"T1-4_Servohalter_Schulter_hinten","servohalter2":"T1-5_Servohalter_Schulter_vorne",
 "scheibe40":"T1-6a_GT2-Scheibe_40Z_hinten","scheibe40_2":"T1-6b_GT2-Scheibe_40Z_vorne","welle":"N-3_Welle_8h6x80_Schulter",
 "haube":"T5-1_Schulterhaube","deckel_r":"T5-2_Wangendeckel_rechts","deckel_l":"T5-3_Wangendeckel_links","abdeckung_v":"T5-4_Abdeckung_vorne",
 "nabe":"T2-1_Oberarm-Nabe_120Z","kopf_l":"T2-2_Ellbogenkopf_links","kopf_r":"T2-3_Ellbogenkopf_rechts","abd_l":"T2-4_Riemenabdeckung_links","abd_r":"T2-5_Riemenabdeckung_rechts","scheibe_ea":"T1-6c_GT2-Scheibe_40Z_Ellbogen_A","scheibe_eb":"T1-6d_GT2-Scheibe_40Z_Ellbogen_B","lager_el":"N-4c_Lager_608_Ellbogen_links","lager_er":"N-4d_Lager_608_Ellbogen_rechts","welle_e":"N-6b_Welle_8h6x80_Ellbogen","riemen_a":"N-7b_Riemen_GT2_200x10","riemen_b":"N-7c_Riemen_GT2_320x10","rollflansch":"T4-5_Rollflansch","lager_roll":"N-5c_Lager_6804_Rollen","lager_nick":"N-4e_Lager_608_Nicken","stift":"N-9_Zylinderstift_ISO8734_8x16","uah_l":"T6-3_Unterarmhaube_links","uah_r":"T6-4_Unterarmhaube_rechts",
 "oa_l":"T6-1_Oberarm-Traegerschale_links","oa_r":"T6-2_Oberarm-Traegerschale_rechts",
 "ua_l":"T3-1_Unterarm_links_mit_GT2-60Z","ua_r":"T3-2_Unterarm_rechts_mit_GT2-60Z","ua_v":"T3-3_Unterarm_vorne","lager":"N-2b_Lager_6806-2RS",
 "anschlag_l":"T0-4a_Brettanschlag_links","anschlag_r":"T0-4b_Brettanschlag_rechts","hand":"T4-1_Handkoerper","kam_halter":"T4-9_Kamerahalter","kamera":"N-10_Arducam_B0468_Platzhalter","zinke":"T4-2_Hand_Lagerzinke","g_basis":"T4-3_Greifer-Basis","g_fuehrung":"T4-4_Greifer-Fuehrungsgehaeuse","ritzel":"T4-6_Ritzel","zst_o":"T4-7a_Zahnstange_oben","zst_u":"T4-7b_Zahnstange_unten","finger_o":"T4-8a_Finger_TPU","finger_u":"T4-8b_Finger_TPU",
 "servo_schulter":"Servo_2a_Schulter_STS3215","servo_schulter2":"Servo_2b_Schulter_STS3215",
 "servo_ellbogen":"Servo_3a_Ellbogen_STS3215","servo_ellbogen2":"Servo_3b_Ellbogen_STS3215",
 "servo_unterarm":"Servo_4_Unterarm-Drehen_STS3215","servo_nicken":"Servo_5_Nicken_STS3032",
 "servo_rollen":"Servo_6_Rollen_STS3032","servo_greifer":"Servo_7_Greifer_STS3032"}
carry = KING_H + 15 + 0.5*KING_H
pose = G.pose_from_target(*kin.target(4, 3, carry))
asm = cq.Assembly(name="Brettspiel-Roboter")
for n, s in G.assemble(*pose):
    r, g, b = mc.to_rgb(G.COL.get(n, "#3a3a3a"))
    asm.add(s, name=NAMEN.get(n, n), color=cq.Color(r, g, b))
import kabel as KB, re
for n, s in KB.koerper(pose):
    asm.add(s, name="Kabel_" + re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_"), color=cq.Color(0.85, 0.1, 0.1))
asm.export("/mnt/user-data/outputs/Brettspiel-Roboter_Baugruppe.step")
print("ok")
