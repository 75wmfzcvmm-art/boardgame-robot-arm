import cadquery as cq, matplotlib.colors as mc, gesamt as G, kin
from params import *
NAMEN = {"grundplatte":"T1-1_Grundplatte","wange_r":"T1-2_Wange_rechts","wange_l":"T1-3_Wange_links",
 "servohalter":"T1-4_Servohalter_Schulter","scheibe40":"T1-5_GT2-Scheibe_40Z","welle":"N-3_Welle_8h6x74",
 "haube":"T5-1_Schulterhaube","deckel_r":"T5-2_Wangendeckel_rechts","deckel_l":"T5-3_Wangendeckel_links",
 "nabe":"T2-1_Oberarm-Nabe_120Z","rohr1":"N-5a_Alurohr_Oberarm_266","halter_e":"T2-2a_Gelenkhalter_Ellbogen",
 "oa_l":"T6-1_Oberarmschale_links","oa_r":"T6-2_Oberarmschale_rechts",
 "u_h":"T3-1_Unterarm-Gabel_Hornseite","u_i":"T3-2_Unterarm-Gabel_Gegenlager","rohr2":"N-5b_Alurohr_Unterarm_117",
 "halter_w":"T2-2b_Gelenkhalter_Handgelenk","ua_l":"T6-3_Unterarmschale_links","ua_r":"T6-4_Unterarmschale_rechts",
 "n_h":"T4-1_Nickgabel_Hornseite","n_i":"T4-2_Nickgabel_Gegenlager","gkoerper":"T4-3_Greiferkoerper","backe":"T4-4_Greiferbacke",
 "servo_schulter":"Servo_2_Schulter","servo_ellbogen":"Servo_3_Ellbogen","servo_nicken":"Servo_4_Nicken",
 "servo_rollen":"Servo_5_Rollen","servo_greifer":"Servo_6_Greifer"}
carry = KING_H + 15 + 0.5*KING_H
pose = G.pose_from_target(*kin.target(4, 3, carry))
asm = cq.Assembly(name="Brettspiel-Roboter")
for n, s in G.assemble(*pose):
    r, g, b = mc.to_rgb(G.COL.get(n, "#3a3a3a"))
    asm.add(s, name=NAMEN.get(n, n), color=cq.Color(r, g, b))
for n, s, c in G.umgebung()[:2]:
    asm.add(s, name="Referenz_" + n, color=cq.Color(0.4, 0.42, 0.45))
asm.export("/mnt/user-data/outputs/Brettspiel-Roboter_Baugruppe.step")
print("ok")
