"""GT2-Riemenscheibe (2 mm Teilung). Zahnprofil vereinfacht nach gaengigen 3D-Druck-Vorlagen
(Lueckenradius 0,555 mm, Zahntiefe 0,75 mm, Aussendurchmesser = Teilkreis - 0,508 mm).
Vor dem finalen Druck ein kurzes Teststueck mit dem echten Riemen pruefen."""
import cadquery as cq
from params import pd

def gt2_teeth(z, width):
    """Verzahnter Zylinder, Achse Z, von z=0 bis z=width."""
    od = pd(z) - 0.508
    r_g, depth = 0.555, 0.75
    c = od/2 - depth + r_g
    body = cq.Workplane("XY").circle(od/2).extrude(width)
    gap = (cq.Workplane("XY").center(c, 0).circle(r_g).extrude(width)
           .union(cq.Workplane("XY").center(c + 0.6, 0).rect(1.2, 2*r_g).extrude(width)))
    cut = gap
    for i in range(1, z):
        cut = cut.union(gap.rotate((0,0,0), (0,0,1), 360.0*i/z))
    return body.cut(cut)

def root_radius(z):
    return (pd(z) - 0.508)/2 - 0.75
