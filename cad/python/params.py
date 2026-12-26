"""Zentrale Parameter Brettspiel-Roboterarm V4 (Dezember 2026). Alle Masse in mm.
Koordinaten: X nach vorne (zum Brett), Y nach links/rechts (Spielerseite: +Y rechts vom Arm aus gesehen links), Z nach oben.
Z = 0 ist die Tischflaeche, X = Y = 0 die Drehachse der Basis.

Grundidee V4: kein Riemen. Jedes grosse Gelenk = ein gedrucktes Zahnrad mit hohlem Lagerzapfen in 6806 + 6804.
Der Oberarm liegt neben der Armebene (Y -74..-44), Turm, Unterarm und Hand liegen in der Mittelebene."""
import math

# --- Druckpassungen: am Drucker von Tobias gemessen (30.11.-16.12.2026), nicht aendern ---
CLEAR = 0.3
BEARING_PRESS = 22.20      # 608 (in V4 nicht mehr noetig)
SEAT_6806 = 42.10          # Aussenring 6806
SEAT_6804 = 32.20          # Aussenring 6804
J30, J20 = 30.0, 20.0      # Zapfen fuer die Innenringe 6806 / 6804
INSERT_HOLE = 4.0          # Gewindeeinsatz M3
INSERT_DEPTH = 6.0
HOLE_COMP = 0.25
M3_CLEAR = 3.7
M3_HEAD_D, M3_HEAD_CB = 6.5, 3.4
M2_CLEAR = 2.4
M2_HEAD_D, M2_HEAD_CB = 4.4, 2.1

# --- Servo STS3215 (Herstellermodell, Servo-Koordinaten) ---
SERVO_X, SERVO_Y = 45.4, 24.8
SERVO_SHAFT_OFF = 12.5
PAD_T, PAD_B = 15.9, -15.9         # Anschraubflaechen Hornseite / Rueckseite
MID_T = 17.0                       # erhabene Mitte auf der Hornseite
HORN_D, HORN_FACE, HORN_T = 20.0, 18.7, 2.5
HORN_PCD = 14.0
HORN_XY = [(sx*7*math.cos(math.radians(45)), sy*7*math.sin(math.radians(45))) for sx in (1, -1) for sy in (1, -1)]
SERVO_MOUNT = [(-16.5, 10.25), (-16.5, -10.25), (4.2, 10.25), (4.2, -10.25)]
HORN_HOLE = 20.8                   # Horn 20,0; 0,4 Luft je Seite
PLUG_X, PLUG_END = -1.55, -25.5    # Stecker: Lage und Ende (Servo-x, Servo-z)

# --- Lager ---
B06 = (30.0, 42.0, 7.0)            # 6806
B04 = (20.0, 32.0, 7.0)            # 6804
LIP06, LIP04 = 19.75, 14.9         # Bordradius (stuetzt nur den Aussenring)
R_BUND = 16.3                      # Anlagebund am Innenring 6806 (Anlage hoechstens D 33, sonst schleift die Dichtscheibe)
FASE_SITZ = 0.6                    # Fase am Rand jedes Lagersitzes gegen Elefantenfuss

# --- Verzahnung ---
MOD = 1.5
Z_R, Z_S, Z_E = 18, 54, 36         # Ritzel, Schulterrad, Ellbogenrad
I_S, I_E = Z_S/Z_R, Z_E/Z_R        # 3,0 und 2,0
CD_S, CD_E = MOD*(Z_R + Z_S)/2, MOD*(Z_R + Z_E)/2      # 54,0 / 40,5
BACKLASH = 0.16                    # Flankenspiel im Teilkreis (beide Raeder zusammen)

# --- Ebenen quer zum Arm (gelten fuer Turm und Ellbogen gleich) ---
Y_LW = -31.0                       # linke Wand aussen
T_LW = 4.0                         # -> innen -27 = Anschraubflaeche der Servos
Y_LI = Y_LW + T_LW
Y_HORN = Y_LI - (HORN_FACE - PAD_T)        # -29,8 Hornflaeche
Y_SPLIT = -12.0                    # Trennebene linke/rechte Haelfte
Y_RW, T_RW = 24.0, 3.0             # rechte Wand aussen
Y_RI = Y_RW - T_RW
Y_A0, Y_A1 = -46.0, -76.0          # Oberarm: Innenflaeche / Aussenflaeche (13,5 mm Zahnbreite)
R_OUT = Y_A0 + 0.8                 # aeussere Stirnflaeche der Ritzel und des Radschutzes
WALL = 2.4
MEMBRAN = 0.3                      # duenne Haut unter Schraubenloechern in Bohrungsdecken: druckt ohne Stuetzen, wird mit der Schraube durchgestossen
R_KERN = 3.5                       # Mittelsaeule in tiefen Bohrungen
T_KREUZ = 2.2                      # vier Stege daran: vier kleine Schaechte statt einer 21-mm-Decke, und nichts steht einzeln auf dem Bett

# --- Hoehen ---
TABLE = 0.0
OLD_Z = 60.0                       # Verschiebung der Basisteile aus V3 (dort Tisch = -60)
Z_DECK = 51.1                      # Oberseite Basisgehaeuse T0-1
Z_HORN1 = 50.9                     # Hornflaeche Basisservo
Z_B0U, Z_B06 = 52.0, 76.0          # Unterkante der beiden 6806 im Lagerturm
Z_TOWER = Z_B06 + 7.0              # 83
Z_DISC = 84.0                      # Unterseite Drehscheibe
DISC_T = 5.0
Z_SHELF = Z_DISC + DISC_T          # 89: Turm steht hier
SHELF_T = 8.5
SV_A = 22.82                       # halber Abstand der Schulterservo-Wellen: 50,0 Grad zwischen den Ritzeln, damit passen beide bei 2048 gleichzeitig ins Rad
SV_Z = Z_SHELF + SHELF_T + 0.55 + SERVO_Y/2    # Wellenhoehe
ZS = round(SV_Z + math.sqrt(CD_S**2 - SV_A**2), 1)     # Schulterachse
SV_Z = ZS - math.sqrt(CD_S**2 - SV_A**2)
R_BASE = 148.5/2

# --- Glieder ---
SHOULDER = (0.0, ZS)
L1, L2 = 335.0, 265.0
L_GRIP = 137.2
GRIP_ZOFF = 0.0
R_HEAD = 27.5                      # Gelenkkopf Turm/Ellbogen
R_ARM = 29.0                       # Oberarmende
BC = 19.5                          # Schraubenkreis Zahnrad/Oberarm

# --- Achse 4 (Unterarm drehen), Unterarmrahmen, X entlang des Unterarms ---
X4 = 70.0                          # Anschraubflaeche Servo
X4_WALL = 4.0
X4_HORN = X4 + (HORN_FACE - PAD_T)         # 72,8
X4_B0 = X4 + X4_WALL + 6.0         # 80: 6806 (Kegel dahinter druckt ohne Stuetzen)
X4_B1 = X4_B0 + 7.0                # 87
X_SPLIT4 = 37.0                    # hier beginnt das Drehgehaeuse

# --- Aufstellung ---
BOARD_T = 15.0
BOARD_EDGE = 120.0
SQUARE, KING_H = 55.0, 95.0
# Hoehe der Brettoberflaeche; die alten Basisteile rechnen in ihrem eigenen System
BOARD_Z = TABLE + BOARD_T
ARM_YOFF = 0.0

if __name__ == "__main__":
    print("ZS", ZS, "SV_Z", round(SV_Z, 2), "CD", CD_S, CD_E, "Y_HORN", Y_HORN)
