import cadquery as cq, os
from params import *
D = "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/STEP"
for f in sorted(os.listdir(D)):
    if not f.startswith("T"): continue
    s = cq.importers.importStep(os.path.join(D, f)).val()
    n = 0; m3 = 0; m2 = 0
    for fc in s.Faces():
        if fc.geomType() == "CYLINDER":
            r = round(fc._geomAdaptor().Cylinder().Radius(), 2)
            if abs(r - INSERT_HOLE/2) < 0.01: n += 1
    if n: print(f"{f[:50]:50s} Einsatzbohrungen (Zylinderflaechen r2,0): {n}")
