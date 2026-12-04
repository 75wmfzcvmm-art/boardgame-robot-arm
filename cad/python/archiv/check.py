import itertools, cadquery as cq, teil1_schulter as t
from params import *
P = {'grundplatte':t.grundplatte().val(),'wange_r':t.wange(1).val(),'wange_l':t.wange(-1).val(),
     'servohalter':t.servohalter().val(),'scheibe_klein':t.scheibe_klein_welt()}
D = t.dummies()
A = {**P, **D}
skip = {frozenset(p) for p in [('welle','nabe'),('welle','scheibe_gross')]}
for a,b in itertools.combinations(A,2):
    if frozenset((a,b)) in skip: continue
    v = A[a].intersect(A[b]).Volume()
    if v > 0.01: print(f'KOLLISION {a} x {b}: {v:.2f} mm3')
# Steckerfreiraum: Kasten hinter Servo-Unterseite in Richtung +Y bis 45
box = cq.Solid.makeBox(16, 22, 18, cq.Vector(t.SERVO_XC+1.55-8, 23.0, t.SERVO_ZC-9))
print('Steckerraum frei in Wange_r:', round(P['wange_r'].intersect(box).Volume(),2), 'mm3')
# Mindestabstaende
for a,b in [('servo','nabe'),('servo','scheibe_gross'),('scheibe_klein','wange_l'),('scheibe_gross','servohalter'),
            ('scheibe_klein','servohalter'),('nabe','wange_r'),('scheibe_klein','grundplatte')]:
    print(f'Abstand {a} - {b}: {A[a].distance(A[b]):.2f} mm')
print('Riemen: Achsabstand', round(C_NOM,1), 'Laenge', BELT_LEN)
