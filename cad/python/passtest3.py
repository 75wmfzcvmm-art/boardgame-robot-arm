"""T0-0c Passtest 6806 (V3.8c): links Aussensitz 42,10 (neu, vorher 42,20 etwas locker),
rechts Stufenzapfen fuer den Innenring (Bohrung 30): unten 30,0, darueber 29,9 / 29,8 / 29,7 (je 4 mm).
Lager von oben auf den Zapfen schieben: Die Stufe, auf der es stramm sitzt, ist das Mass fuer den Zapfen von T3-3."""
import cadquery as cq
import ellbogen as eb

def passtest3():
    b = cq.Workplane("XY").box(100, 62, 2.0, centered=(False, True, False))
    seat = cq.Workplane("XY").center(26, 0).circle(eb.BRG_SEAT/2 + 3.0).extrude(2.0 + eb.BRG[2])
    seat = seat.cut(cq.Workplane("XY").workplane(offset=2.0).center(26, 0).circle(eb.BRG_SEAT/2).extrude(eb.BRG[2] + 1))
    b = b.union(seat).cut(cq.Workplane("XY").center(26, 0).circle(eb.BRG_SEAT/2 - 3.0).extrude(3))   # Boden offen: Lager wieder herausdruecken
    z = 2.0
    for d in (30.0, 29.9, 29.8, 29.7):
        b = b.union(cq.Workplane("XY").workplane(offset=z).center(76, 0).circle(d/2).extrude(4.0)); z += 4.0
    b = b.cut(cq.Workplane("XY").center(76, 0).circle(12.0).extrude(z + 1))                          # hohl, spart Material
    for x, t in ((26, "42,10"), (76, "30,0 unten")):
        b = b.cut(cq.Workplane("XY").workplane(offset=1.4).center(x, -28).text(t, 4.5, 1.0, kind="bold"))
    return b

if __name__ == "__main__":
    p = passtest3(); v = p.val(); print(v.isValid(), round(v.Volume()/1000, 1), "cm3")
    cq.exporters.export(p, "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/STL/T0-0c_Passtest_6806.stl", tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(p, "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/STEP/T0-0c_Passtest_6806.step")
