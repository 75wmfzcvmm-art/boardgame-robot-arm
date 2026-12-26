"""Zentrale Parameter Brettspiel-Roboterarm. Alle Masse in mm.
Koordinaten: X nach vorne (Armrichtung), Y seitlich, Z nach oben.
Z = 0 ist die Oberseite des Drehtellers (= Unterseite der Schulter-Grundplatte),
X = Y = 0 ist die Drehachse der Basis."""
import math

# --- Druck-Toleranzen (nach Testdruck anpassen) ---
CLEAR = 0.3            # Spiel pro Seite fuer Passungen mit Luft
BEARING_PRESS = 22.15  # Lagersitz 608 (Aussen 22) fuer Presspassung im Druck
INSERT_HOLE = 4.0      # Loch fuer M3-Gewindeeinsatz (Aussen 4,5-5); mit Testkoerper pruefen
INSERT_DEPTH = 6.0
# Durchgangsloecher ISO 273 Reihe "mittel"; Senkungen fuer Zylinderschrauben ISO 4762 nach DIN 974-1
# (M3: Senk-D 6,5 / Tiefe 3,4; M2: 4,4 / 2,1). Gedruckte Loecher werden etwas kleiner: nach dem Druck
# mit Spiralbohrer auf Nennmass aufbohren.
M3_CLEAR = 3.4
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
TT_PITCH, TT_HOLE = 83.0, 2.0          # Loecher zum Drehteller (wie Tobias' Datei)
RECESS_D, RECESS_T = 50.0, 2.0         # Aussparung unten (wie Tobias' Datei)
CABLE_SLOT = (17.5, 21.5, -7.5, 7.5)   # Kabelschlitz X/Y (wie Tobias' Datei)

# --- Schulter ---
SHOULDER = (15.0, 80.0)                # Schulterachse X, Z
GAP = 60.0                             # Innenabstand der Wangen
CHEEK_T = 10.0
SHAFT_D = 8.0
BEARING = (8.0, 22.0, 7.0)             # 608-2RS
BEARING_LIP_D = 16.0

# --- Riemen GT2 ---
GT2_PITCH = 2.0
Z_SMALL, Z_BIG = 40, 120               # Untersetzung 1:3
BELT_W = 9.0
TEETH_W = 10.0                         # Zahnbreite der Scheiben
FLANGE_T = 1.2
BELT_LEN = 320.0                       # geschlossener Riemen, 160 Zaehne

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
SERVO_XP = SHOULDER[0] - math.sqrt(C_NOM**2 - _dz**2)   # Wellen-X nominal
SERVO_XC = SERVO_XP + SERVO_SHAFT_OFF                    # Gehaeusemitte X
SLOT_BACK, SLOT_FWD = 5.0, 3.0  # Verstellweg Riemenspannung

# --- Gliederlaengen (neu optimiert: Schulter mit 1:3, Ellbogen direkt) ---
L1, L2 = 330.0, 260.0
L_GRIP = 126.5          # Nickachse bis Greifpunkt (entlang Greifer, mit Rollachse)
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
BOARD_Z = -33.0         # Brettoberflaeche relativ zur Drehteller-Oberseite
SQUARE = 55.0
KING_H = 95.0

if __name__ == "__main__":
    print(f"PD klein {pd(Z_SMALL):.2f}, gross {pd(Z_BIG):.2f}, Achsabstand {C_NOM:.1f}")
    print(f"Servowelle X {SERVO_XP:.1f}, Z {SERVO_ZC:.1f}; Gehaeuse X {SERVO_XC-SERVO_X/2:.1f}..{SERVO_XC+SERVO_X/2:.1f}")
