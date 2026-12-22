"""Zentrale Konfiguration der Arm-Software.

Geometrie kommt aus ``cad/python/params.py`` (eine Quelle fuer CAD und Software).
Alles, was am echten Arm erst gemessen werden muss (Servo-Richtung, Nullpunkt,
Gelenkgrenzen), steht unten in ``SERVOS`` bzw. ``JOINT_LIMITS_DEG`` und wird mit
``python -m arm.calibrate`` ermittelt und in ``config/servo_calibration.json``
gespeichert.

Koordinaten (wie im CAD): X nach vorne (vom Arm zum Brett), Y seitlich
(a-Linie -Y, h-Linie +Y), Z nach oben. Ursprung: Drehachse der Basis auf
Hoehe der Drehteller-Oberseite. Alle Laengen in mm, Winkel intern in rad.
"""
from __future__ import annotations

import json
import math
import runpy
from dataclasses import dataclass, field, asdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_PARAMS_FILE = REPO_ROOT / "cad" / "python" / "params.py"
CALIB_FILE = REPO_ROOT / "config" / "servo_calibration.json"


def _load_cad_params() -> dict:
    """Liest params.py aus dem CAD-Ordner (reines Python, nur ``math``)."""
    if _PARAMS_FILE.exists():
        return runpy.run_path(str(_PARAMS_FILE))
    # Fallback, falls das Paket ohne CAD-Ordner verwendet wird (Werte V3.6)
    return dict(SHOULDER=(15.0, 80.0), L1=330.0, L2=260.0, L_GRIP=126.2, GRIP_ZOFF=0.0,
                ARM_YOFF=0.0, BOARD_EDGE=120.0, BOARD_Z=-45.0, SQUARE=55.0, KING_H=95.0,
                Z_SMALL=40, Z_BIG=120)


_P = _load_cad_params()


@dataclass(frozen=True)
class ArmGeometry:
    shoulder_r: float = _P["SHOULDER"][0]   # Schulterachse: Abstand zur Basisachse
    shoulder_z: float = _P["SHOULDER"][1]   # Schulterachse: Hoehe
    l1: float = _P["L1"]                    # Oberarm (Schulter -> Ellbogen)
    l2: float = _P["L2"]                    # Unterarm (Ellbogen -> Nickachse)
    l_grip: float = _P["L_GRIP"]            # Nickachse -> Greifpunkt
    grip_zoff: float = _P.get("GRIP_ZOFF", 0.0)
    arm_yoff: float = _P.get("ARM_YOFF", 0.0)
    # Huellkoerper fuer die Kollisionspruefung (aus CAD V3.6, greifer2.py / hand3.py, mit Reserve)
    r_upper: float = 42.0                   # Oberarm inkl. Riemen und Schalen
    r_fore: float = 36.0                    # Unterarm inkl. Hauben
    r_wrist: float = 28.0                   # Nickgelenk, Rollservo, Rollflansch
    housing_above_grip: float = 18.4        # Unterkante Backentraeger ueber dem Greifpunkt (X_FB[0])
    housing_h: float = 55.0                 # Greifergehaeuse: Hoehe (Greiferservo + Fuehrung)
    housing_r: float = 30.0                 # Greifergehaeuse: Umkreis 45 x 37 mm
    finger_len: float = 32.0 + 4.0          # Finger inkl. Fuss (greifer2.F_LEN + Fuss)
    finger_below_grip: float = 0.55 * 32.0  # Fingerspitze unter dem Greifpunkt
    finger_depth: float = 11.0              # Finger in Schliessrichtung
    finger_width: float = 14.0              # Finger quer zur Schliessrichtung
    grip_half_min: float = 3.0              # greifer2.G_MIN
    grip_half_max: float = 20.0             # greifer2.G_MAX


@dataclass(frozen=True)
class BoardGeometry:
    edge_x: float = _P["BOARD_EDGE"]        # Basisachse -> Brettkante (Reihe 1)
    z: float = _P["BOARD_Z"]                # Brettoberflaeche
    square: float = _P["SQUARE"]


@dataclass(frozen=True)
class CameraMount:
    """Handkamera innomaker U20CAM-1080P auf dem Handkoerper (cad/python/kamera.py, V3.8e).

    Koordinaten wie hand3 (Glied 3): ``x`` von der Nickachse Richtung Greifer, ``z`` zur
    Handoberseite (Kamera rollt nicht mit). Platine und Lochbild gemessen, Objektiv noch Annahme."""
    x_plate: float = 42.0          # Vorderseite Halterplatte (kamera.X_PLATE)
    x_sensor: float = 42.0 + 6.0 + 1.6   # Platinenvorderseite (X_PLATE + STANDOFF + BOARD_T)
    z: float = 44.05               # Kameramitte ueber der Werkzeugachse (kamera.Z_CAM)
    pcb: float = 32.1              # Platine quadratisch (gemessen)
    back: float = 6.0              # Bauteile/Stecker hinter der Platine
    lens_d: float = 16.0           # M12-Halter + Objektiv (Annahme, noch messen)
    lens_l: float = 22.0
    tilt_deg: float = 8.0          # nach unten zur Greiferachse (kamera.CAM_TILT)
    # Optisches Zentrum: Annahme wenige mm vor dem Sensor. Blickwinkel laut Haendler ca. 130 Grad
    # diagonal (Weitwinkel mit Verzeichnung); horizontal ~110 Grad. Genaue Werte liefert
    # ``python -m vision.calibrate`` (ChArUco).
    x_optical: float = 42.0 + 6.0 + 1.6 + 8.0
    hfov_deg: float = 110.0


GEOM = ArmGeometry()
BOARD = BoardGeometry()
CAMERA = CameraMount()

# Gelenkreihenfolge wie cad/python/kin.py:gelenke()
JOINTS = ("base", "shoulder", "elbow", "forearm_roll", "wrist_pitch", "wrist_roll")

# Gelenkgrenzen in Grad (relativ, wie kin.gelenke). Annahmen aus CAD V3.6 mit Reserve;
# nach dem Zusammenbau mit `python -m arm.calibrate --limits` pruefen.
JOINT_LIMITS_DEG = {
    "base": (-110.0, 110.0),
    "shoulder": (12.0, 125.0),   # 113 Grad * 3 = 339 Grad am Servo (eine Umdrehung)
    "elbow": (-165.0, -5.0),
    "forearm_roll": (-90.0, 90.0),
    "wrist_pitch": (-150.0, 60.0),
    "wrist_roll": (-170.0, 170.0),
}

# Maximale Gelenkgeschwindigkeit/-beschleunigung fuer die Bahnplanung (Gelenkseite).
# STS3215 @12 V: Datenblatt ca. 0,222 s/60 Grad bei 7,4 V; wir planen mit 180 Grad/s am
# Servo und teilen durch die Untersetzung. Konservativ, am Arm hochsetzen, wenn ruhig.
SERVO_MAX_DEG_S = 180.0
JOINT_VMAX_DEG_S = {
    "base": 90.0, "shoulder": SERVO_MAX_DEG_S / 3.0, "elbow": SERVO_MAX_DEG_S / 1.5,
    "forearm_roll": 120.0, "wrist_pitch": 120.0, "wrist_roll": 150.0,
}
CART_VMAX = 220.0     # mm/s Transport
CART_AMAX = 600.0     # mm/s^2
CART_VMAX_VERT = 180.0  # mm/s senkrecht, solange die Finger noch weit weg sind
CART_VMAX_FINE = 40.0   # mm/s auf den letzten 25 mm beim Greifen/Absetzen


# Versorgung wie eingekauft (docs/Einkaufsliste_Elektrik.csv, Entwicklungsverlauf):
#   STS3215 (12-V-Variante) am Netzteil Mean Well GST60A12-P1J, 12 V / 5 A
#   STS3032 am Step-Down Mini560 Pro, 5 V / 5 A (zulaessig 4,8-6 V)
# ``stop``: ausserhalb sofort anhalten bzw. gar nicht einschalten, ``warn``: Meldung.
POWER_RAILS = {
    "sts3215": dict(name="12 V", nominal=12.0, stop=(9.0, 13.2), warn_below=10.8, supply_a=5.0,
                    source="Netzteil GST60A12 (12 V / 5 A)"),
    "sts3032": dict(name="5 V", nominal=5.0, stop=(4.6, 6.3), warn_below=4.8, supply_a=5.0,
                    source="Mini560 Pro (5 V / 5 A)"),
}
RAIL_CURRENT_FRACTION = 0.9      # Dauerstrom hoechstens 90 % des Netzteils ...
RAIL_OVER_S = 0.6                # ... laenger als 0,6 s darueber -> Stopp (Anlaufspitzen sind ok)


@dataclass
class ServoSpec:
    """Zuordnung Gelenk -> Busservo. ticks = center + dir*ratio*Gelenkwinkel*4096/360 + offset."""
    id: int
    joint: str          # Gelenkname oder "gripper"
    model: str          # "sts3215" (12 V) oder "sts3032" (5 V)
    ratio: float = 1.0  # Untersetzung Servo:Gelenk
    dir: int = 1        # +1/-1, bei der Kalibrierung bestimmen
    offset: int = 0     # Ticks, bei der Kalibrierung bestimmen
    center: int = 2048
    min_ticks: int = 0
    max_ticks: int = 4095


def default_servos() -> list[ServoSpec]:
    """Servo-Nummern wie in der Montageanleitung (Servo 7 = Nicken).

    Ohne Kalibrierung liegt die Mitte des Gelenkbereichs auf Servomitte (2048); die echten
    Werte (dir, offset) schreibt ``python -m arm.calibrate``."""
    servos = [
        ServoSpec(1, "base", "sts3215"),
        # Schulter 1:3: Gelenk 10..140 Grad -> 390 Grad am Servo waere > 1 Umdrehung. Die Schachpartie
        # braucht nur 22..106 Grad (252 Grad am Servo) -> passt in eine Umdrehung, wenn der Nullpunkt
        # (offset) so gelegt wird, dass 64 Grad Gelenk ungefaehr Servomitte 2048 ist.
        ServoSpec(2, "shoulder", "sts3215", ratio=_P["Z_BIG"] / _P["Z_SMALL"]),
        ServoSpec(3, "shoulder", "sts3215", ratio=_P["Z_BIG"] / _P["Z_SMALL"]),
        ServoSpec(4, "elbow", "sts3215", ratio=60 / 40, dir=1),
        ServoSpec(5, "elbow", "sts3215", ratio=60 / 40, dir=-1),
        ServoSpec(6, "forearm_roll", "sts3215"),
        ServoSpec(7, "wrist_pitch", "sts3032"),
        ServoSpec(8, "wrist_roll", "sts3032"),
        ServoSpec(9, "gripper", "sts3032"),
    ]
    for sv in servos:
        if sv.joint in JOINT_LIMITS_DEG:
            mid = sum(JOINT_LIMITS_DEG[sv.joint]) / 2
            sv.offset = -int(round(sv.dir * sv.ratio * mid * 4096 / 360))
    return servos


@dataclass
class Calibration:
    servos: list[ServoSpec] = field(default_factory=default_servos)
    port: str = "/dev/ttyUSB0"      # Windows: "COM3"
    baudrate: int = 1_000_000
    # Greifer: Ticks pro mm halbe Oeffnung (Ritzel m1 z24 -> r = 12 mm)
    gripper_ticks_per_mm: float = 4096 / (2 * math.pi * 12.0)
    gripper_closed_ticks: int = 2048  # Ticks bei halber Oeffnung G_MIN, kalibrieren
    gripper_dir: int = 1

    def save(self, path: Path = CALIB_FILE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = CALIB_FILE) -> "Calibration":
        if not path.exists():
            return cls()
        d = json.loads(path.read_text(encoding="utf-8"))
        d["servos"] = [ServoSpec(**s) for s in d["servos"]]
        return cls(**d)
