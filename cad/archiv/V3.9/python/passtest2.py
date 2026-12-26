"""T0-0b Stufen-Passungstest (11.12.): erster Passtest war ueberall deutlich zu eng.
Pro Passung 4 Ringe mit steigendem Durchmesser, Massangabe auf der Lasche. Ringe statt Platte: wenig Material, schnell."""
import cadquery as cq
H, WALL = 5.0, 4.0
REIHEN = [("6806", [42.4, 42.6, 42.8, 43.0]),
          ("6804", [32.4, 32.6, 32.8, 33.0]),
          ("W",    [8.40, 8.55, 8.70, 8.85]),
          ("S",    [8.30, 8.45, 8.60, 8.75]),
          ("M3",   [3.50, 3.70, 3.90, 4.10])]
def ring(d, txt):
    ro = d/2 + WALL
    r = cq.Workplane("XY").circle(ro).circle(d/2).extrude(H)
    tab = cq.Workplane("XY").center(0, -ro - 3.5).rect(max(16, 0), 9).extrude(H).edges("|Z").fillet(1.5)
    r = r.union(tab).cut(cq.Workplane("XY").circle(d/2).extrude(H))
    lab = (cq.Workplane("XY").workplane(offset=H - 0.6).center(0, -ro - 3.7)
           .text(txt, 3.6, 1.0, combine=False, halign="center", valign="center", kind="bold"))
    return r.cut(lab), ro
def platte():
    out = None; y = 0.0; loecher = []
    for name, ds in REIHEN:
        ro_max = ds[-1]/2 + WALL
        pitch = max(2*ro_max + 4, 20)
        y -= ro_max + 2
        xs = []
        for i, d in enumerate(ds):
            x = i*pitch
            r, ro = ring(d, ("%.2f" % d).rstrip("0").rstrip(".")); r = r.translate((x, y, 0)); xs.append(x); loecher.append((x, y, d))
            out = r if out is None else out.union(r)
        # Steg zwischen den Ringen + Kennung links
        bar = cq.Workplane("XY").center((xs[0] + xs[-1])/2, y).rect(xs[-1] - xs[0], 4).extrude(2.0)
        out = out.union(bar)
        lab = cq.Workplane("XY").center(xs[0] - ro_max - 9, y).rect(14, 9).extrude(H).edges("|Z").fillet(1.5)
        lab = lab.cut(cq.Workplane("XY").workplane(offset=H - 0.6).center(xs[0] - ro_max - 9, y)
                      .text(name, 4.0, 1.0, combine=False, halign="center", valign="center", kind="bold"))
        out = out.union(lab).union(cq.Workplane("XY").center(xs[0] - ro_max - 2, y).rect(6, 4).extrude(2.0))
        y -= ro_max + 2 + 9
    for x, y0, d in loecher:
        out = out.cut(cq.Workplane("XY").workplane(offset=-1).center(x, y0).circle(d/2).extrude(H + 2))
    return out
if __name__ == "__main__":
    p = platte(); v = p.val(); b = v.BoundingBox()
    print(v.isValid(), len(p.solids().vals()), "%.0f x %.0f x %.0f mm, %.1f cm3, ca. %.0f g" % (b.xlen, b.ylen, b.zlen, v.Volume()/1000, v.Volume()/1000*1.27))
    cq.exporters.export(p, "out/T0-0b_Stufen-Passungstest.stl", tolerance=0.02, angularTolerance=0.05)
    cq.exporters.export(p, "out/T0-0b_Stufen-Passungstest.step")
