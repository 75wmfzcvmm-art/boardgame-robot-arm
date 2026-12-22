"""Gelenkwinkel <-> Servo-Ticks und Abfahren einer geplanten Bahn am echten Arm.

Doppelte Antriebe (Schulter 2+3, Ellbogen 4+5) bekommen immer im selben Paket ihre Ziele,
damit sie nie gegeneinander arbeiten. Waehrend der Fahrt wird regelmaessig geprueft:
  - Schleppfehler (Soll/Ist) jedes Gelenks
  - beide Servos eines Doppelantriebs zeigen dasselbe Gelenk an
  - Temperatur und Last, Fehlerbits der Servos
  - Spannung je Versorgung (12 V fuer STS3215, 5 V fuer STS3032) und Gesamtstrom gegen das
    Netzteil bzw. den 5-V-Wandler
Vor dem Einschalten prueft ``enable()`` die Spannungen: so faellt eine Verwechslung (STS3032 an
12 V, Netzteil aus) auf, bevor sich etwas bewegt.
Bei einer Verletzung haelt der Arm sofort an (aktuelle Ist-Position wird neues Ziel).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np

from .config import JOINTS, POWER_RAILS, RAIL_CURRENT_FRACTION, RAIL_OVER_S, Calibration, ServoSpec
from .servo_bus import error_names
from .trajectory import DT

TICKS_PER_DEG = 4096 / 360.0


def joint_to_ticks(s: ServoSpec, angle_rad: float) -> int:
    t = s.center + s.offset + s.dir * s.ratio * math.degrees(angle_rad) * TICKS_PER_DEG
    t = int(round(t))
    if not s.min_ticks <= t <= s.max_ticks:
        raise ValueError(f"Servo {s.id} ({s.joint}): {t} Ticks ausserhalb {s.min_ticks}..{s.max_ticks}")
    return t


def ticks_to_joint(s: ServoSpec, ticks: int) -> float:
    return math.radians((ticks - s.center - s.offset) / (s.dir * s.ratio * TICKS_PER_DEG))


@dataclass
class Limits:
    max_follow_deg: float = 8.0     # Schleppfehler am Gelenk
    max_pair_deg: float = 3.0       # Unterschied zwischen den Servos eines Doppelantriebs
    max_temp_c: int = 65
    max_load_pct: float = 85.0
    check_every: int = 5            # alle 5 Takte (= 10 Hz) zuruecklesen
    # Greifkontrolle (Entwicklungsverlauf: Last- und Positionswert des Greiferservos statt Sensor).
    # Figur gefasst, wenn der Servo mind. ``grip_min_gap_mm`` vor dem Sollwert stehen bleibt ODER
    # mind. ``grip_min_load_pct`` Last zeigt (TPU-Finger geben nach). Am Arm nachmessen.
    grip_check: bool = True
    grip_min_gap_mm: float = 0.4
    grip_min_load_pct: float = 10.0


class SafetyStop(RuntimeError):
    pass


def check_voltage(spec: ServoSpec, volt: float) -> str | None:
    """Fehlermeldung, wenn die Spannung fuer dieses Servomodell ausserhalb des Fensters liegt."""
    rail = POWER_RAILS.get(spec.model)
    if rail is None or volt is None:
        return None
    lo, hi = rail["stop"]
    if volt > hi:
        hint = (" - STS3032 an 12 V? Sofort ausschalten, Verteiler und Mini560 pruefen"
                if spec.model == "sts3032" else " - falsches Netzteil?")
        return f"Servo {spec.id} ({spec.model.upper()}) meldet {volt:.1f} V, erlaubt bis {hi:.1f} V{hint}"
    if volt < lo:
        hint = (" - Mini560 angeschlossen und eingestellt?" if spec.model == "sts3032"
                else " - 12-V-Netzteil an? Kabel/Stecker pruefen")
        return f"Servo {spec.id} ({spec.model.upper()}) meldet nur {volt:.1f} V (mind. {lo:.1f} V){hint}"
    return None


def rail_summary(specs: list[ServoSpec], stats: dict) -> list[dict]:
    """Je Versorgung: kleinste Spannung, Summe der Stroeme, Grenze. ``stats``: id -> Status."""
    out = []
    for model, rail in POWER_RAILS.items():
        ids = [s.id for s in specs if s.model == model and s.id in stats]
        if not ids:
            continue
        volts = [stats[i].voltage for i in ids]
        amps = sum(getattr(stats[i], "current_ma", 0.0) for i in ids) / 1000.0
        out.append(dict(name=rail["name"], source=rail["source"], volt=round(min(volts), 2),
                        current=round(amps, 2), limit=rail["supply_a"], servos=len(ids),
                        low=min(volts) < rail["warn_below"]))
    return out


class Arm:
    def __init__(self, bus, calib: Calibration | None = None, limits: Limits | None = None):
        self.bus = bus
        self.cal = calib or Calibration.load()
        self.lim = limits or Limits()
        self.by_joint: dict[str, list[ServoSpec]] = {}
        for s in self.cal.servos:
            self.by_joint.setdefault(s.joint, []).append(s)
        self.ids = [s.id for s in self.cal.servos]
        self.spec_by_id = {s.id: s for s in self.cal.servos}
        self._last = None
        self._over_since: dict[str, float] = {}
        self.last_stats: dict = {}

    # ---------------------------------------------------------------- Umrechnung
    def gripper_ticks(self, half_open_mm: float) -> int:
        from .config import GEOM
        return int(round(self.cal.gripper_closed_ticks + self.cal.gripper_dir *
                         (half_open_mm - GEOM.grip_half_min) * self.cal.gripper_ticks_per_mm))

    def gripper_half_from_ticks(self, ticks: int) -> float:
        from .config import GEOM
        return GEOM.grip_half_min + (ticks - self.cal.gripper_closed_ticks) / (
            self.cal.gripper_dir * self.cal.gripper_ticks_per_mm)

    def check_grip(self, commanded_half: float, piece_half: float) -> dict:
        """Hat der Greifer etwas gefasst? Liest Position und Last des Greiferservos."""
        specs = self.by_joint.get("gripper", [])
        if not specs or not self.lim.grip_check:
            return dict(ok=True, skipped=True)
        st = self.bus.status(specs[0].id)
        half = self.gripper_half_from_ticks(st.position)
        gap = half - commanded_half
        load = abs(st.load) / 10.0
        ok = gap >= self.lim.grip_min_gap_mm or load >= self.lim.grip_min_load_pct
        return dict(ok=ok, width=round(2 * half, 1), expected=round(2 * piece_half, 1),
                    gap=round(gap, 2), load=round(load, 1))

    def goals_for(self, q, half_open: float) -> dict[int, int]:
        out = {}
        for name, ang in zip(JOINTS, q):
            for s in self.by_joint.get(name, []):
                out[s.id] = joint_to_ticks(s, ang)
        for s in self.by_joint.get("gripper", []):
            out[s.id] = self.gripper_ticks(half_open)
        return out

    def read_joints(self) -> dict[str, list[float]]:
        res = {}
        for name, specs in self.by_joint.items():
            if name == "gripper":
                continue
            res[name] = [ticks_to_joint(s, self.bus.position(s.id)) for s in specs]
        return res

    # ---------------------------------------------------------------- Fahren
    def enable(self):
        missing = [i for i in self.ids if not self.bus.ping(i)]
        if missing:
            raise SafetyStop(f"Servos antworten nicht: {missing}")
        # Verdrahtung pruefen, bevor Drehmoment anliegt (12 V und 5 V am selben Bus)
        stats = {i: self.bus.status(i) for i in self.ids}
        problems = [m for i, st in stats.items() if (m := check_voltage(self.spec_by_id[i], st.voltage))]
        if problems:
            raise SafetyStop("; ".join(problems))
        errs = {i: error_names(st.error) for i, st in stats.items() if st.error & ~1}
        if errs:
            raise SafetyStop("Servos melden Fehler: " + ", ".join(f"{i}: {'/'.join(n)}" for i, n in errs.items()))
        # Doppelantriebe vor dem Einschalten vergleichen
        self._check_pairs(self.read_joints())
        self.bus.torque(self.ids, True)

    def disable(self):
        self.bus.torque(self.ids, False)

    def move_to(self, q, half_open: float, duration: float = 3.0):
        """Langsame Anfahrt aus der aktuellen Lage (z. B. nach dem Einschalten) in Gelenkkoordinaten."""
        cur = self.read_joints()
        q0 = np.array([np.mean(cur[j]) if j in cur else 0.0 for j in JOINTS])
        n = max(2, int(duration / DT))
        s = np.linspace(0, 1, n)
        s = s ** 3 * (10 - 15 * s + 6 * s * s)
        qs = q0[None, :] + s[:, None] * (np.asarray(q) - q0)[None, :]
        self.play(np.arange(n) * DT, qs, np.full(n, half_open))

    def play(self, t, q, grip, on_tick=None):
        """Streamt die Bahn im 50-Hz-Takt. ``on_tick(i)`` wird je Takt aufgerufen (z. B. Anzeige)."""
        t0 = time.perf_counter()
        prev = None
        try:
            for i in range(len(t)):
                goals = self.goals_for(q[i], grip[i])
                # Geschwindigkeit so, dass der Servo bis zum naechsten Takt genau ankommt (+20 %)
                spd = {k: int(abs(v - prev[k]) / DT * 1.2) + 50 if prev else 400 for k, v in goals.items()}
                self.bus.sync_goal({k: (v, spd[k]) for k, v in goals.items()})
                prev = goals
                if i % self.lim.check_every == 0:
                    self._monitor(q[i])
                if on_tick:
                    on_tick(i)
                # Takt halten (kein Aufholen in Spruengen, sonst ruckt es)
                wait = t0 + t[i] + DT - time.perf_counter()
                if wait > 0:
                    time.sleep(wait)
        except (SafetyStop, KeyboardInterrupt):
            self.hold()
            raise

    def hold(self):
        """Sofortiger Halt: jede Achse bekommt ihre Ist-Position als Ziel."""
        goals = {}
        for i in self.ids:
            try:
                goals[i] = (self.bus.position(i), 300)
            except Exception:
                pass
        if goals:
            self.bus.sync_goal(goals)

    # ---------------------------------------------------------------- Ueberwachung
    def _check_pairs(self, joints):
        for name, vals in joints.items():
            if len(vals) > 1 and math.degrees(max(vals) - min(vals)) > self.lim.max_pair_deg:
                raise SafetyStop(f"{name}: Doppelantrieb uneinig ({[round(math.degrees(v), 1) for v in vals]} Grad) "
                                 "- Richtung/Offset in der Kalibrierung pruefen, Riemen gesprungen?")

    def _monitor(self, q_cmd):
        # ein Lesebefehl je Servo (Position, Last, Spannung, Temperatur) ~ 1 ms bei 1 Mbaud
        stats = {i: self.bus.status(i) for i in self.ids}
        self.last_stats = stats
        joints = {name: [ticks_to_joint(s, stats[s.id].position) for s in specs]
                  for name, specs in self.by_joint.items() if name != "gripper"}
        self._check_pairs(joints)
        for name, cmd in zip(JOINTS, q_cmd):
            if name not in joints:
                continue
            err = math.degrees(abs(np.mean(joints[name]) - cmd))
            if err > self.lim.max_follow_deg:
                raise SafetyStop(f"{name}: Schleppfehler {err:.1f} Grad - blockiert oder Kollision?")
        for i, st in stats.items():
            if st.temperature > self.lim.max_temp_c:
                raise SafetyStop(f"Servo {i}: {st.temperature} Grad C")
            if abs(st.load) / 10.0 > self.lim.max_load_pct:
                raise SafetyStop(f"Servo {i}: Last {abs(st.load) / 10:.0f} %")
            bad = st.error & ~1               # Spannungsbit wird unten genauer geprueft
            if bad:
                raise SafetyStop(f"Servo {i} meldet Fehler: {'/'.join(error_names(bad))}")
            msg = check_voltage(self.spec_by_id[i], st.voltage)
            if msg:
                raise SafetyStop(msg + " (Spannung eingebrochen?)")
        now = time.monotonic()
        for r in rail_summary(self.cal.servos, stats):
            if r["current"] > r["limit"] * RAIL_CURRENT_FRACTION:
                since = self._over_since.setdefault(r["name"], now)
                if now - since > RAIL_OVER_S:
                    raise SafetyStop(f"{r['name']}-Versorgung: {r['current']:.1f} A ueber "
                                     f"{RAIL_OVER_S:.1f} s (Grenze {r['limit'] * RAIL_CURRENT_FRACTION:.1f} A, "
                                     f"{r['source']}) - blockiert ein Gelenk?")
            else:
                self._over_since.pop(r["name"], None)
