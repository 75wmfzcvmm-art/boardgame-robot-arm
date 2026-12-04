import os, cadquery as cq, teil1_schulter as t
from render import render
out = "out"; os.makedirs(out, exist_ok=True)
P = {"T1-1_Grundplatte": t.grundplatte().val(), "T1-2_Wange_rechts": t.wange(1).val(),
     "T1-3_Wange_links": t.wange(-1).val(), "T1-4_Servohalter": t.servohalter().val(),
     "T1-5_GT2_40Z_Servo": t.scheibe_klein()[0].val()}
for k, v in P.items():
    cq.exporters.export(v, f"{out}/{k}.step"); cq.exporters.export(v, f"{out}/{k}.stl", tolerance=0.02, angularTolerance=0.1)
D = t.dummies()
asm = cq.Assembly(name="Schulter")
cols = {"T1-1_Grundplatte":"steelblue","T1-2_Wange_rechts":"darkorange","T1-3_Wange_links":"darkorange","T1-4_Servohalter":"seagreen"}
for k, v in P.items():
    shape = t.scheibe_klein_welt() if k.startswith("T1-5") else v
    asm.add(shape, name=k, color=cq.Color(cols.get(k, "gold")))
for k in ("servo","welle","lager_r","lager_l","scheibe_gross","nabe"):
    asm.add(D[k], name="Referenz_"+k, color=cq.Color("gray"))
asm.save(f"{out}/Schulter_Baugruppe.step")
items = [(P["T1-1_Grundplatte"],"steelblue",1),(P["T1-2_Wange_rechts"],"darkorange",1),(P["T1-3_Wange_links"],"darkorange",1),
         (P["T1-4_Servohalter"],"seagreen",1),(t.scheibe_klein_welt(),"gold",1),(D["servo"],"dimgray",1),
         (D["welle"],"silver",1),(D["scheibe_gross"],"khaki",0.5)]
render(items, f"{out}/schulter_vorne.png", azim=-125, elev=20)
render(items, f"{out}/schulter_hinten.png", azim=-40, elev=25)
render([i for i in items if i[1] not in ("darkorange",)], f"{out}/schulter_ohne_wangen.png", azim=-110, elev=15)
