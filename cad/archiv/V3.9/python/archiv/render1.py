import teil1_schulter as t
from render import render
P = [(t.grundplatte().val(),"steelblue",1),(t.wange(1).val(),"darkorange",1),(t.wange(-1).val(),"darkorange",1),
     (t.servohalter().val(),"seagreen",1),(t.scheibe_klein_welt(),"gold",1)]
D = t.dummies()
R = [(D["servo"],"dimgray",1),(D["welle"],"silver",1),(D["lager_r"],"lightgray",1),(D["lager_l"],"lightgray",1)]
render(P+R+[(D["scheibe_gross"],"khaki",1)], "out/schulter_vorne.png", azim=-125, elev=18, title="Schulter mit Platzhalter für die 120er-Scheibe (Oberarm)")
render(P+R, "out/schulter_hinten.png", azim=-35, elev=22, title="Schulter von hinten: Servo, Servohalter, 40er-Scheibe")
