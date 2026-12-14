"""Zentrale Parameter Brettspiel-Roboterarm. Alle Masse in mm.
Koordinaten: X nach vorne (Armrichtung), Y seitlich, Z nach oben.
Z = 0 ist die Oberseite des Drehtellers (= Unterseite der Schulter-Grundplatte),
X = Y = 0 ist die Drehachse der Basis."""
import math

# --- Druck-Toleranzen (nach Testdruck anpassen) ---
CLEAR = 0.3            # Spiel pro Seite fuer Passungen mit Luft
BEARING_PRESS = 22.20  # Lagersitz 608: Testdruck 30.11. (Ring 3 = 22,20 sitzt fest, 22,10/22,15 zu eng)
INSERT_HOLE = 4.0      # Loch fuer M3-Gewindeeinsatz (Aussen 4,5-5); mit Testkoerper pruefen
SHAFT_HOLE = 8.30      # Welle 8 h6 im Druckteil, Schiebesitz (Stufentest 11.12.: 8,30 laesst sich von Hand einschieben, 8,25 zu eng)
PIN_HOLE = 8.25        # Stift 8 x 16 eingepresst, Presssitz knapp unter dem Schiebesitz (8,15 war zu eng)
HOLE_COMP = 0.25       # Testdruck 30.11.: Bohrungen kommen ca. 0,25-0,35 mm zu klein, Passbohrungen werden um diesen Wert groesser gezeichnet
INSERT_DEPTH = 6.0
# Durchgangsloecher ISO 273 Reihe "mittel"; Senkungen fuer Zylinderschrauben ISO 4762 nach DIN 974-1
# (M3: Senk-D 6,5 / Tiefe 3,4; M2: 4,4 / 2,1). Gedruckte Loecher werden etwas kleiner: nach dem Druck
# mit Spiralbohrer auf Nennmass aufbohren.
M3_CLEAR = 3.7        # Stufentest 11.12.: 3,5-4,1 passen, 3,7 am besten (vorher 3,4 zu eng)
M3_HEAD_D, M3_HEAD_CB = 6.5, 3.4
M2_CLEAR = 2.4
M2_HEAD_D, M2_HEAD_CB = 4.4, 2.1
M3_NUT_SW, M3_NUT_H = 5.5, 2.4     # Sechskantmutter ISO 4032 M3 (SW 5,5, m 2,4)

# --- Servo STS3215 (aus offiziellem STEP, SO-ARM100 Repo) ---
SERVO_X, SERVO_Y = 45.4, 24.8          # Gehaeuse quer zur Welle
SERVO_CASE_TOP, SERVO_CASE_BOT = 17.0, -16.1   # entlang Welle, Servo-Koordinaten
SERVO_SHAFT_OFF = 12.5                 # Welle aus Gehaeusemitte versetzt (Servo-x)
HORN_D, HORN_FACE = 20.0, 18.7         # Horn-Durchmesser, Hornflaeche (Servo-z)
HORN_PCD = 14.0                        # 4 Loecher auf Lochkreis 14 mm, 45 Grad versetzt
HORN_SCREW_HEAD = (5.4, 1.5)           # mittlere Hornschraube: Kopf-D, Hoehe ueber Horn
SERVO_MOUNT = [(-16.5, 10.25), (-16.5, -10.25), (4.2, 10.25), (4.2, -10.25)]  # M2 auf Hornseite

# --- Drehteller-Platte (ersetzt "1.Layerbasis", Masse von Tobias uebernommen) ---
PLATE, PLATE_T = 95.0, 8.0             # Tobias: 5 mm; 8 mm fuer Gewindeeinsaetze
TT_PITCH, TT_HOLE = 81.35, 2.0         # Drehteller-Lochbild: gemessen 11.12. innen 77,35 + Loch 4,0 = 81,35 Mitte-Mitte (vorher 83 aus alter Datei)
RECESS_D, RECESS_T = 50.0, 2.0         # Aussparung unten (wie Tobias' Datei)
CABLE_SLOT = (2.0, 14.0, 23.5, 29.0)   # V3.5: Kabelschlitz X/Y, innerhalb der Drehteller-Oeffnung (r < 33), neben Servo 2b

# --- Schulter ---
SHOULDER = (15.0, 80.0)                # Schulterachse X, Z
GAP = 60.0                             # Innenabstand der Wangen
CHEEK_T = 14.5         # V3.7: Schulterwangen nach aussen verdickt (vorher 10), Platz unter dem Schultergehaeuse; Steckertaschen 8 tief, Haut 6,5
SHAFT_D = 8.0
BEARING = (8.0, 22.0, 7.0)             # 608-2RS
BEARING_LIP_D = 16.0

# --- Riemen GT2 ---
GT2_PITCH = 2.0
Z_SMALL, Z_BIG = 40, 120               # Untersetzung 1:3
BELT_W = 10.0                          # V3.2b: 10-mm-Riemen
TEETH_W = 11.0                         # Zahnbreite der Scheiben (Riemen 10 mm)
FLANGE_T = 1.2
BELT_LEN = 350.0                       # geschlossener Riemen, 175 Zaehne (Doppelantrieb)

def pd(z): return z * GT2_PITCH / math.pi

def center_distance(L, D, d):
    """Achsabstand fuer Riemenlaenge L (Naeherung offener Riemen)."""
    a = 2.0; b = math.pi*(D+d)/2 - L; c = (D-d)**2/4
    return (-b + math.sqrt(b*b - 4*a*c)) / (2*a)

C_NOM = center_distance(BELT_LEN, pd(Z_BIG), pd(Z_SMALL))

# --- Servo-Lage (Schulterantrieb) ---
SERVO_FACE_Y = -10.0      # Gehaeuse-Oberseite (Hornseite) bei Y
HOLDER_T = 4.0            # Dicke Servohalter-Wand
HOLDER_FLOOR = 4.0        # Boden unter dem Servo
SERVO_ZC = PLATE_T + HOLDER_FLOOR + SERVO_Y/2      # Wellenhoehe
_dz = SHOULDER[1] - SERVO_ZC
SERVO_XP = -46.0          # Schulterservo hinten: Wellen-X (Riemen 350 mm ueber 3 Scheiben)
SERVO2_XP = 19.0          # Schulterservo vorne: Wellen-X
SERVO_XC = SERVO_XP + SERVO_SHAFT_OFF                    # Gehaeusemitte X
SLOT_BACK, SLOT_FWD = 5.0, 3.0  # Verstellweg Riemenspannung

# --- Gliederlaengen (neu optimiert: Schulter mit 1:3, Ellbogen direkt) ---
L1, L2 = 330.0, 260.0
L_GRIP = 137.2        # V3.8: Nickachse bis Greifpunkt (greifer2.L_GRIP3), STS3032 gemessen (+11)
GRIP_ZOFF = 0.0       # V3.3: Greifer symmetrisch zur Rollachse
GRIP_OFF = 0.0          # Greifpunkt liegt auf der Greiferachse

# --- Glieder aus Alu-Vierkantrohr 15x15x1,5 (EN AW-6060, Masse nach DIN EN 755-9) ---
TUBE = 15.0
TUBE_FIT = 15.4         # Aufnahme (0,2 mm Spiel pro Seite)
SOCKET_DEPTH = 40.0

# --- Gelenkservos (Ellbogen, Handgelenk): Horn zeigt nach -Y ---
Z_MID = 0.6             # Gehaeusemitte entlang der Welle (Servo-z)
IDLER_FACE = -17.7      # Gegenlager-Horn (Servo-z)
STANDOFF = 14.1         # Abstand Gegenlager -> Gabelplatte (Freiraum fuer Stecker)

# --- Aufstellung (Annahmen, bitte pruefen) ---
BOARD_EDGE = 120.0      # Basisachse bis Brettkante
BOARD_Z = -45.0         # Brettoberflaeche relativ zur Drehteller-Oberseite (V3.5: Basis 12 mm hoeher)
SQUARE = 55.0
KING_H = 95.0

if __name__ == "__main__":
    print(f"PD klein {pd(Z_SMALL):.2f}, gross {pd(Z_BIG):.2f}, Achsabstand {C_NOM:.1f}")
    print(f"Servowelle X {SERVO_XP:.1f}, Z {SERVO_ZC:.1f}; Gehaeuse X {SERVO_XC-SERVO_X/2:.1f}..{SERVO_XC+SERVO_X/2:.1f}")

ARM_YOFF = 0.0         # V3.2: Unterarm liegt in der Oberarmebene (Ellbogen ueber Riemen)
