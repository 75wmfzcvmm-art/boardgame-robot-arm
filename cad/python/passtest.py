"""T0-0 Passungstest (V3.6): vor den grossen Teilen drucken. Lagersitze 6806/6804, Wellenbohrung, Stiftbohrung, Einsatzbohrungen."""
import cadquery as cq
from params import *
import ellbogen as eb, hand3 as h3
def passtest():
    L, B, H = 128.0, 58.0, 7.0
    p = cq.Workplane("XY").box(L, B, H, centered=False).edges("|Z").fillet(3)
    holes = [(25, 31, eb.BRG_SEAT, "6806"), (72, 31, h3.RB_SEAT, "6804"),
             (100, 46, SHAFT_D + HOLE_COMP, "W"), (100, 31, SHAFT_D + HOLE_COMP - 0.1, "S"),
             (116, 46, INSERT_HOLE - 0.2, "-"), (116, 31, INSERT_HOLE, "o"), (116, 16, INSERT_HOLE + 0.2, "+"),
             (100, 16, M3_CLEAR, "M3")]
    for x, y, d, t in holes:
        p = p.cut(cq.Workplane("XY").workplane(offset=-1).center(x, y).circle(d/2).extrude(H + 2))
    for x, y, d, t in holes:
        p = p.cut(cq.Workplane("XY").workplane(offset=H - 0.6).text(t, 4.5, 1.0, combine=False, halign="center", valign="center")
                  .translate((x, y - d/2 - 3.6, 0)))
    return p
if __name__ == "__main__":
    s = passtest().val(); print(s.isValid(), round(s.Volume()/1000, 1))
