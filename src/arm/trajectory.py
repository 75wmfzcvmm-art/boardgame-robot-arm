"""Ruckarme Bahnen: kartesische Geradenstuecke mit Zeitverlauf 5. Ordnung (Minimum-Jerk).

s(tau) = 10 tau^3 - 15 tau^4 + 6 tau^5 hat am Anfang und Ende Geschwindigkeit 0 und
Beschleunigung 0. Jedes Segment startet und endet daher ohne Ruck-Spitze, auch wenn
Segmente aneinandergehaengt werden. Spitzenwerte: v = 1,875 L/T, a = 5,774 L/T^2.

Die Gelenkwinkel werden an jedem Abtastpunkt (Standard 50 Hz) per Rueckwaertsrechnung
bestimmt. Danach wird die Dauer so lange gestreckt, bis kein Gelenk seine Grenzgeschwindigkeit
ueberschreitet.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .config import CART_AMAX, CART_VMAX, JOINT_VMAX_DEG_S, JOINTS
from .kinematics import DOWN, check_limits, inverse

DT = 0.02  # 50 Hz, Taktrate beim Streamen an die Servos

V_PEAK = 1.875
A_PEAK = 5.7735


def min_jerk(tau: np.ndarray) -> np.ndarray:
    return tau ** 3 * (10 - 15 * tau + 6 * tau ** 2)


class JointLimitError(ValueError):
    pass


@dataclass
class Segment:
    """Ein Bahnstueck: Greifpunkt, Schliesswinkel und halbe Oeffnung laufen gemeinsam von 0 nach 1."""
    p0: np.ndarray
    p1: np.ndarray
    ang0: float
    ang1: float
    open0: float
    open1: float
    label: str
    vmax: float = CART_VMAX
    amax: float = CART_AMAX
    t_min: float = 0.0
    ignore: frozenset = frozenset()   # Figuren, die in diesem Stueck beruehrt werden duerfen
    min_clear: float = 8.0            # geforderter Mindestabstand in mm
    held: str | None = None           # gehaltene Figur (wird mitgefuehrt)
    events: list = field(default_factory=list)  # Ereignisse am Segmentende: ("attach"/"detach", id)

    def duration(self) -> float:
        L = float(np.linalg.norm(self.p1 - self.p0))
        # Drehung des Greifers und Oeffnen/Schliessen brauchen auch Zeit
        rot = abs(self.ang1 - self.ang0)
        t_rot = V_PEAK * rot / math.radians(120)
        t_open = V_PEAK * abs(self.open1 - self.open0) / 40.0
        if L < 1e-9:
            return max(self.t_min, t_rot, t_open, 0.15)
        return max(V_PEAK * L / self.vmax, math.sqrt(A_PEAK * L / self.amax), t_rot, t_open, self.t_min)

    def sample(self, T: float, dt: float = DT):
        n = max(2, int(math.ceil(T / dt)) + 1)
        t = np.linspace(0.0, T, n)
        s = min_jerk(t / T)
        pts = self.p0[None, :] + s[:, None] * (self.p1 - self.p0)[None, :]
        ang = self.ang0 + s * (self.ang1 - self.ang0)   # Planer legt die Drehrichtung fest
        opn = self.open0 + s * (self.open1 - self.open0)
        return t, pts, ang, opn


@dataclass
class Trajectory:
    """Abgetastete Gelenkbahn, fertig zum Streamen oder Animieren."""
    t: list = field(default_factory=list)        # s
    q: list = field(default_factory=list)        # 6 Gelenkwinkel (rad)
    grip: list = field(default_factory=list)     # halbe Oeffnung (mm)
    label: list = field(default_factory=list)    # Index in labels
    labels: list = field(default_factory=list)
    events: list = field(default_factory=list)   # (t, "attach"/"detach", piece_id)
    marks: list = field(default_factory=list)    # (t, Text) z. B. Zugbeginn
    min_clear: list = field(default_factory=list)  # (label, Abstand, was)

    @property
    def duration(self) -> float:
        return self.t[-1] if self.t else 0.0

    def append_samples(self, t, q, grip, label: str):
        if label not in self.labels:
            self.labels.append(label)
        li = self.labels.index(label)
        # der erste Punkt eines Segments ist der letzte des Vorgaengers -> nicht doppelt speichern
        start, t0 = (1, self.t[-1]) if self.t else (0, 0.0)
        for i in range(start, len(t)):
            self.t.append(float(t0 + t[i]))
            self.q.append(np.asarray(q[i], dtype=float))
            self.grip.append(float(grip[i]))
            self.label.append(li)

    def as_arrays(self):
        return np.array(self.t), np.array(self.q), np.array(self.grip)


def solve_segment(seg: Segment, dt: float = DT, roll_prev: float | None = None):
    """Abtasten + IK + Geschwindigkeitsbegrenzung. Liefert (t, q, open).

    roll_prev: Rollwinkel am Ende des vorherigen Segments. Da der Parallelgreifer bei
    +180 Grad gleich greift, wird der Rollverlauf um Vielfache von 180 Grad verschoben,
    damit er stetig anschliesst."""
    vmax = np.radians([JOINT_VMAX_DEG_S[j] for j in JOINTS])
    T = seg.duration()
    for _ in range(8):
        t, pts, ang, opn = seg.sample(T, dt)
        q = np.array([inverse(*p, tool_pitch=DOWN, close_angle=a) for p, a in zip(pts, ang)])
        # Rollwinkel stetig halten (Parallelgreifer: +-90 Grad gleichwertig, aber kein Sprung)
        q[:, 5] = np.unwrap(q[:, 5], period=math.pi)
        if roll_prev is not None:
            q[:, 5] += math.pi * round((roll_prev - q[0, 5]) / math.pi)
        dq = np.abs(np.diff(q, axis=0)) / np.diff(t)[:, None]
        ratio = float(np.max(dq / vmax[None, :])) if len(dq) else 0.0
        if ratio <= 1.0:
            break
        T *= ratio * 1.05
    for qi in q:
        bad = check_limits(qi)
        if bad:
            raise JointLimitError(f"{seg.label}: Gelenkgrenze verletzt: {', '.join(bad)}")
    return t, q, opn
