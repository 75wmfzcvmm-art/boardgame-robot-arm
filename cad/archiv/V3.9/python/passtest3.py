"""T0-0c Passtest 6806 (V3.8d, schlank): zwei kleine Ringe ohne Grundplatte.
Ring A: Aussensitz 42,10, 4 mm hoch, Wand 1,6, unten 1-mm-Bord als Anschlag.
Ring B: Stufenzapfen fuer den Innenring (Bohrung 30), je 3 mm: unten 30,0, darueber 29,9 / 29,8 / 29,7, Wand 1,6.
Lager von oben auf Ring B schieben: Die Stufe, auf der es stramm sitzt, ist das Mass fuer den Zapfen von T3-3."""
import cadquery as cq
import ellbogen as eb

def ring_a():
    r = eb.BRG_SEAT/2
    a = cq.Workplane("XY").circle(r + 1.6).extrude(5.0)
    a = a.cut(cq.Workplane("XY").workplane(offset=1.0).circle(r).extrude(5))
    return a.cut(cq.Workplane("XY").circle(r - 1.5).extrude(2))

def ring_b():
    b = None; z = 0.0
    for d in (30.0, 29.9, 29.8, 29.7):
        s = cq.Workplane("XY").workplane(offset=z).circle(d/2).extrude(3.0)
        b = s if b is None else b.union(s); z += 3.0
    return b.cut(cq.Workplane("XY").circle(29.7/2 - 1.6).extrude(z + 1))

def passtest3():
    return ring_a().union(ring_b().translate((48, 0, 0)))

if __name__ == "__main__":
    for n, p in (("A", ring_a()), ("B", ring_b())):
        print(n, round(p.val().Volume()/1000*1.27, 1), "g PETG")
    p = passtest3()
    cq.exporters.export(p, "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/STL/T0-0c_Passtest_6806.stl", tolerance=0.01, angularTolerance=0.1)
    cq.exporters.export(p, "/mnt/user-data/outputs/Brettspiel-Roboter_CAD/STEP/T0-0c_Passtest_6806.step")
