"""Zahnraeder mit hohlem Lagerzapfen (Schulter, Ellbogen), Ritzel, Haltescheibe. Rahmen: Gelenkachse = Y-Achse durch den Ursprung."""
from arm import *

Y_G0, Y_G1 = -32.5, Y_A0           # Zahnkranz
Y_END = Y_RW - 0.3                 # Stirnflaeche Zapfen (Haltescheibe klemmt den Innenring des 6804)
Y_STEP = Y_RW - 7.0 - 0.1          # Absatz vor dem 6804-Innenring (0,1 kuerzer: leichte Vorspannung)
BORE = 7.0                         # Kabelbohrung Radius
WIN = (-15.0, 3.0)                 # Kabelfenster im Zapfen
GEAR_SCREWS = [(BC*math.cos(math.radians(a)), BC*math.sin(math.radians(a))) for a in (30, 90, 150, 210, 270, 330)]
END_SCREWS = [(5.6*math.cos(math.radians(a)), 5.6*math.sin(math.radians(a))) for a in (90, 210, 330)]

def rad_mit_zapfen(z, fenster):
    """z = Zaehnezahl, fenster = Richtung des Kabelfensters in Grad (XZ-Ebene, im Rahmen des Oberarms)."""
    g = nach_y(zahnrad(z, Y_G0 - Y_G1), 0, 0, Y_G0)
    g = g.union(cyl_y(0, 0, R_BUND, Y_G0 - 0.1, Y_LW))                       # Anlagebund am 6806-Innenring
    g = g.union(cyl_y(0, 0, J30/2, Y_LW - 0.1, -23.6))
    g = g.union(cone_y(0, 0, J30/2 - 0.4, 12.0, -23.7, -19.0)).union(cyl_y(0, 0, 12.0, -19.1, Y_STEP - 1.6))
    g = g.union(cone_y(0, 0, 12.0, 11.4, Y_STEP - 1.7, Y_STEP))              # Absatz (nur Innenring, 6804: d1 ca. 23)
    g = g.union(cyl_y(0, 0, J20/2, Y_STEP - 0.1, Y_END - 0.6)).union(cone_y(0, 0, J20/2, J20/2 - 0.6, Y_END - 0.61, Y_END))
    g = g.cut(cyl_y(0, 0, BORE, Y_G1 - 1, WIN[1] - BORE)).cut(cone_y(0, 0, BORE, 1.0, WIN[1] - BORE - 0.01, WIN[1] - 1))  # Kabelbohrung mit 45-Grad-Ende
    w = box(0, 20, WIN[0], WIN[1], -5.5, 5.5).edges("|X").fillet(3.0)
    g = g.cut(w.val().rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), -fenster))
    g = g.cut(cone_y(0, 0, BORE + 2.0, BORE, Y_G1 - 0.01, Y_G1 + 2.0))        # Kabel nicht ueber eine Kante ziehen
    for x, zz in GEAR_SCREWS: g = g.cut(einsatz_y(x, zz, Y_G1, +1))
    for x, zz in END_SCREWS: g = g.cut(einsatz_y(x, zz, Y_END, -1))
    if z > 40:                                                             # Erleichterung Schulterrad
        for a in range(0, 360, 60):
            c = (29.7*math.cos(math.radians(a)), 29.7*math.sin(math.radians(a)))
            g = g.cut(cyl_y(*c, 6.0, Y_G1 - 1, Y_G0 + 1))
    return g

def haltescheibe():
    d = cyl_y(0, 0, 12.9, Y_RW, Y_RW + 3.5).edges(">Y").chamfer(0.6)
    d = d.cut(cyl_y(0, 0, 14, Y_RW - 1, Y_RW + 0.4).cut(cyl_y(0, 0, 11.4, Y_RW - 2, Y_RW + 1)))      # beruehrt nur den Innenring
    return d.cut(holes_y(END_SCREWS, M3_CLEAR, Y_RW - 1, Y_RW + 5))
Y_HS = Y_RW + 3.5                                                           # Kopfauflage Haltescheibe

R_LEN = Y_HORN - R_OUT                                                       # Ritzel gesamt (Horn bis Stirnflaeche)
R_SEAT = 12.6                                                               # Klemmlaenge M3x16 (3,4 mm im Horn): kurze Kopfsenkung, Zahnfuss bleibt voll
def ritzel(spiel=BACKLASH/2, marke=0):
    """Achse Z: z=0 = Hornflaeche, waechst nach aussen. marke = Anzahl Kerben (Spielstufe)."""
    zs = Y_HORN + 32.0                                                      # Beginn Verzahnung
    r = zahnrad(Z_R, R_LEN - zs, spiel).translate((0, 0, zs))
    r = r.union(cq.Workplane("XY").circle(HORN_D/2).extrude(zs + 0.1))
    for x, y in HORN_XY:
        r = r.cut(cyl_z(x, y, M3_CLEAR/2 - 0.1, -1, 40)).cut(cyl_z(x, y, 2.9, R_SEAT, 40))
    r = r.cut(cyl_z(0, 0, 3.3, -1, 2.2)).cut(cyl_z(0, 0, 1.6, 0, 40))
    for i in range(marke): r = r.cut(cyl_z(8.6*math.cos(math.radians(90*i)), 8.6*math.sin(math.radians(90*i)), 0.7, R_LEN - 0.8, 40))      # Kerben zwischen den Schrauben
    return r
def ritzel_auf(x, z, dreh): return nach_y(ritzel(), x, z, Y_HORN, dreh)

# Zahnstellung: Ritzel an (x, z) relativ zum Rad im Ursprung; Radwinkel q (Grad, positiv = X nach Z)
def ritzel_winkel(z_rad, phi, q):
    """phi = Richtung vom Rad zum Ritzel. Zahn des Rades muss auf Luecke des Ritzels treffen."""
    i = z_rad/Z_R
    # Rad: Zahnmitten bei q + k*360/z. Abweichung im Eingriff (Richtung phi) in Zahnteilungen:
    u = ((phi - q)/(360/z_rad)) % 1.0
    # Ritzel sieht den Eingriff bei phi+180; dort muss die Teilungsphase 0,5 - u sein (Gegensinn)
    a = (phi + 180) - (0.5 - u)*(360/Z_R)
    # gleichwertige Zahnstellungen: die nehmen, deren Schraubenkreuz am naechsten bei 0/90/180/270 Grad liegt (Horn auf 2048)
    return min((a + 360/Z_R*n for n in range(9)), key=lambda w: abs((w + 45) % 90 - 45))

if __name__ == "__main__":
    for n, s in (("schulterrad", rad_mit_zapfen(Z_S, -146)), ("ellbogenrad", rad_mit_zapfen(Z_E, 180)), ("ritzel", ritzel()), ("scheibe", haltescheibe())):
        b = s.val().BoundingBox(); print(n, s.val().isValid(), len(s.solids().vals()), round(s.val().Volume()/1000, 1), [round(v, 1) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)])
    G = rad_mit_zapfen(Z_S, -146)
    for q in (0, 3.1, 17):
        g = place(G, T_roty(-math.radians(q)))
        for sx in (1, -1):
            dx, dz = sx*SV_A, SV_Z - ZS; phi = math.degrees(math.atan2(dz, dx))
            r = ritzel_auf(dx, dz, ritzel_winkel(Z_S, phi, q)).val()
            print("Eingriff", q, sx, "Ueberschneidung", round(g.intersect(r).Volume(), 2), "Abstand", round(g.distance(r), 3))
