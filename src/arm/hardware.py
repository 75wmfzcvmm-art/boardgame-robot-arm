"""Gelenkwinkel <-> Servo-Ticks und Abfahren einer geplanten Bahn am echten Arm.

Doppelte Antriebe (Schulter 2+3, Ellbogen 4+5) bekommen immer im selben Paket ihre Ziele,
damit sie nie gegeneinander arbeiten. Waehrend der Fahrt wird regelmaessig geprueft:
  - Schleppfehler (Soll/Ist) jedes Gelenks
  - beide Servos eines Doppelantriebs zeigen dasselbe Gelenk an
  - Temperatur und Last
Bei einer Verletzung haelt der Arm sofort an (aktuelle Ist-Position wird neues Ziel).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np

from .config import JOINTS, Calibration, ServoSpec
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


class SafetyStop(RuntimeError):
    pass


class Arm:
    def __init__(self, bus, calib: Calibration | None = None, limits: Limits | None = None):
        self.bus = bus
        self.cal = calib or Calibration.load()
        self.lim = limits or Limits()
        self.by_joint: dict[str, list[ServoSpec]] = {}
        for s in self.cal.servos:
            self.by_joint.setdefault(s.joint, []).append(s)
        self.ids = [s.id for s in self.cal.servos]
        self._last = None

    # ---------------------------------------------------------------- Umrechnung
    def gripper_ticks(self, half_open_mm: float) -> int:
        from .config import GEOM
        return int(round(self.cal.gripper_closed_ticks + self.cal.gripper_dir *
                         (half_open_mm - GEOM.grip_half_min) * self.cal.gripper_ticks_per_mm))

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
