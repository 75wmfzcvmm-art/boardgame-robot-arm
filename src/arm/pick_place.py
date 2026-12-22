"""Spielunabhaengiges Greifen und Absetzen mit Kollisionsvermeidung.

Ablauf pro Umsetzen (``move_item``):
  1. Transport zur Stelle ueber der Figur (Hoehe aus den Figuren im Korridor berechnet),
     unterwegs Greifer oeffnen und auf die freieste Schliessrichtung drehen
  2. senkrecht langsam absenken auf Greifhoehe
  3. schliessen (Figur wird angehaengt)
  4. senkrecht anheben
  5. Transport zum Ziel, Schliessrichtung fuer das Ziel einstellen
  6. absenken, oeffnen (Figur wird abgelegt), anheben

Jede Pose jedes Stuecks wird gegen alle Figuren, das Brett und die gehaltene Figur geprueft.
Ist der Abstand zu klein, wird die Transporthoehe erhoeht und neu geplant; reicht auch das nicht,
wird mit einer Fehlermeldung abgebrochen, statt eine unsichere Bewegung auszufuehren.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from .collision import Cylinder, arm_capsules, capsule_cylinder_distance, pose_clearance
from .config import BOARD, CART_VMAX_FINE, CART_VMAX_VERT, GEOM
from .kinematics import DOWN, forward, inverse
from .trajectory import JointLimitError, Segment, Trajectory, solve_segment


@dataclass
class Item:
    """Ein greifbares Objekt (Spielfigur, Spielstein ...)."""
    id: str
    x: float
    y: float
    height: float
    base_r: float      # Radius des Fusses (Huellzylinder)
    grasp_h: float     # Greifhoehe ueber der Unterseite
    grasp_d: float     # Durchmesser an der Greifstelle
    z0: float = BOARD.z
    close_dirs: tuple | None = None  # erlaubte Schliessrichtungen (Weltwinkel, Grad); None = alle
    body_r: float | None = None      # Radius des Koerpers oberhalb des Fusses (None: aus grasp_d)
    foot_h: float = 0.3              # Anteil der Hoehe, der als breiter Fuss zaehlt

    def shape(self, x=None, y=None, z0=None) -> tuple[Cylinder, Cylinder]:
        """Huelle aus zwei Zylindern: breiter Fuss + schmalerer Koerper bis zur Spitze."""
        x = self.x if x is None else x
        y = self.y if y is None else y
        z0 = self.z0 if z0 is None else z0
        zf = z0 + self.foot_h * self.height
        br = self.body_r if self.body_r is not None else max(self.grasp_d / 2 + 3.0, 0.6 * self.base_r)
        return (Cylinder(x, y, z0, zf, self.base_r), Cylinder(x, y, zf, z0 + self.height, br))


class PlanningError(RuntimeError):
    pass


SAFETY = 12.0          # mm Mindestabstand beim Transport
FINE_CLEAR = 2.0       # mm Mindestabstand Finger <-> Nachbarfiguren beim Greifen
OPEN_MARGIN = 5.0      # mm Luft je Seite beim Anfahren
SQUEEZE = 1.0          # mm, um die der Greifer weiter schliesst als der Figurdurchmesser
GRIP_CHECK_DELAY = 0.15  # s nach dem Schliessen: Greifkontrolle (Servo hat aufgeholt, Arm hebt erst langsam)
Z_MIN_TRANSIT = 70.0   # mm ueber dem Brett, mindestens
PLACE_GAP = 1.0        # mm, Figur wird knapp ueber dem Brett losgelassen
SLOW_ZONE = 25.0       # mm ueber Greif-/Absetzhoehe: hier nur langsam fahren


class PickPlacePlanner:
    def __init__(self, items: dict[str, Item], start=(170.0, 0.0, BOARD.z + 230.0)):
        self.items = dict(items)
        self.traj = Trajectory()
        self.pos = np.array(start, dtype=float)
        self.ang = 0.0                          # Schliessrichtung (Weltwinkel)
        self.open = GEOM.grip_half_max * 0.6
        self.roll = None
        self.held: str | None = None
        self.released: str | None = None   # gerade abgestellte Figur (Finger noch drumherum)
        self.log: list[str] = []

    # ---------------------------------------------------------------- Hilfsfunktionen
    def _obstacles(self) -> dict[str, tuple[Cylinder, ...]]:
        return {k: it.shape() for k, it in self.items.items() if k != self.held}

    def approach_half_open(self, it: Item) -> float:
        return min(GEOM.grip_half_max, it.grasp_d / 2 + OPEN_MARGIN)

    def best_close_angle(self, x: float, y: float, z_grip: float, half_open: float,
                         skip: set[str], allowed=None) -> tuple[float, float]:
        """Schliessrichtung (Weltwinkel) mit dem groessten Abstand der Finger zu Nachbarfiguren."""
        obst = {k: c for k, c in self._obstacles().items() if k not in skip
                and math.hypot(c[0].x - x, c[0].y - y) < 120}
        best = (-math.inf, 0.0)
        for deg in (allowed or range(0, 180, 15)):
            a = math.radians(deg)
            try:
                q = inverse(x, y, z_grip, DOWN, a)
            except ValueError:
                continue
            caps = [c for c in arm_capsules(q, half_open) if c.name.startswith("Finger")]
            d = min((capsule_cylinder_distance(c, o) for c in caps for sh in obst.values() for o in sh),
                    default=99.0)
            # bei Gleichstand: kleinere Drehung gegenueber der aktuellen Stellung bevorzugen
            turn = abs((a - self.ang + math.pi / 2) % math.pi - math.pi / 2)
            score = min(d, 40.0) - 0.01 * turn
            if score > best[0]:
                best = (score, a, d)
        if best[0] == -math.inf:
            raise PlanningError(f"keine Greifrichtung bei ({x:.0f}, {y:.0f}) erreichbar")
        return best[1], best[2]

    def transit_height(self, p_from: np.ndarray, p_to: np.ndarray, below_grip: float) -> float:
        """Greifpunkthoehe, bei der Figur/Finger alle Figuren im Korridor sicher ueberfliegen."""
        a, b = p_from[:2], p_to[:2]
        ab = b - a
        L2 = float(ab @ ab) or 1e-9
        top = BOARD.z
        held_r = self.items[self.held].base_r if self.held else GEOM.housing_r
        for k, sh in self._obstacles().items():
            c = sh[0]
            pc = np.array([c.x, c.y])
            t = min(1.0, max(0.0, float((pc - a) @ ab) / L2))
            if np.linalg.norm(a + t * ab - pc) < c.r + held_r + 40.0:
                top = max(top, sh[-1].z1)
        # +4 mm: Abtastreserve der Kollisionspruefung, damit der erste Versuch meist passt
        return max(top + SAFETY + 4.0 + below_grip, BOARD.z + Z_MIN_TRANSIT)

    def _run(self, seg: Segment, check: bool = True) -> float:
        """Plant ein Segment, prueft es und haengt es an. Liefert den kleinsten Abstand."""
        t, q, opn = solve_segment(seg, roll_prev=self.roll)
        if self.roll is not None and abs(q[0, 5] - self.roll) > math.radians(1):
            raise PlanningError(f"{seg.label}: Rollgelenk wuerde springen")
        worst = (math.inf, "")
        if check:
            obst = self._obstacles()
            held = None
            for i in range(len(q)):          # jede Pose (50 Hz) pruefen
                if seg.held:
                    it = self.items[seg.held]
                    gx, gy, gz = forward(q[i]).grip
                    held = (seg.held, it.shape(gx, gy, gz - it.grasp_h))
                c = pose_clearance(q[i], opn[i], obst, held=held, ignore=set(seg.ignore))
                if c.distance < worst[0]:
                    worst = (c.distance, c.what)
            if worst[0] < seg.min_clear:
                raise _TooClose(seg.label, worst)
        self.traj.append_samples(t, q, opn, seg.label)
        self.traj.min_clear.append((seg.label, worst[0], worst[1]))
        for ev, pid in seg.events:
            self.traj.events.append((self.traj.t[-1], ev, pid))
        self.pos, self.ang, self.open, self.roll = seg.p1.copy(), seg.ang1, seg.open1, float(q[-1, 5])
        return worst[0]

    # ---------------------------------------------------------------- Bewegungen
    def travel(self, target: np.ndarray, ang: float, half_open: float, label: str):
        """Senkrecht hoch auf Transporthoehe, waagrecht hinueber, (Absenken macht der Aufrufer)."""
        below = (self.items[self.held].grasp_h if self.held else GEOM.finger_below_grip)
        z = self.transit_height(self.pos, target, below)
        for attempt in range(6):
            snapshot = (len(self.traj.t), len(self.traj.events), len(self.traj.min_clear),
                        self.pos.copy(), self.ang, self.open, self.roll, self.released)
            try:
                if self.pos[2] < z - 0.5:
                    # senkrecht hoch; die eben abgestellte Figur steht noch zwischen den Fingern
                    ign = frozenset({self.released}) if self.released else frozenset()
                    self._run(Segment(self.pos, np.array([*self.pos[:2], z]), self.ang, self.ang,
                                      self.open, self.open, label + ": anheben", vmax=CART_VMAX_VERT,
                                      held=self.held, ignore=ign, min_clear=FINE_CLEAR))
                    self.released = None
                top = np.array([target[0], target[1], z])
                # Schliessrichtung ist nur bis auf 180 Grad bestimmt: kuerzeste Drehung zuerst,
                # die andere Drehrichtung, falls das Rollgelenk sonst an den Anschlag kaeme
                near = ang + math.pi * round((self.ang - ang) / math.pi)
                cands = sorted((near, near + math.pi, near - math.pi), key=lambda a: abs(a - self.ang))
                for a1 in cands:
                    try:
                        self._run(Segment(self.pos, top, self.ang, a1, self.open, half_open,
                                          label + ": Transport", held=self.held, min_clear=SAFETY))
                        break
                    except JointLimitError:
                        continue
                else:
                    raise PlanningError(f"{label}: Rollgelenk erreicht die Zielrichtung nicht")
                return z
            except _TooClose as e:
                self._rollback(snapshot)
                self.log.append(f"{label}: {e} -> Transporthoehe +20 mm")
                z += 20.0
        raise PlanningError(f"{label}: keine kollisionsfreie Transporthoehe gefunden")

    def _rollback(self, snap):
        n, ne, nc, pos, ang, opn, roll, self.released = snap
        del self.traj.t[n:], self.traj.q[n:], self.traj.grip[n:], self.traj.label[n:]
        del self.traj.events[ne:], self.traj.min_clear[nc:]
        self.pos, self.ang, self.open, self.roll = pos, ang, opn, roll

    def _vertical(self, z_to: float, z_slow: float, label: str, **kw):
        """Senkrecht fahren: zuegig bis ``z_slow``, die Strecke unterhalb von ``z_slow`` langsam.
        Jeder Teil hat einen eigenen Minimum-Jerk-Verlauf (kurzer Halt am Uebergang)."""
        a, o = self.ang, self.open
        x, y, z = self.pos
        down = z_to < z
        speeds = [CART_VMAX_VERT, CART_VMAX_FINE] if down else [CART_VMAX_FINE, CART_VMAX_VERT]
        for zz, v in zip((z_slow, z_to), speeds):
            if (down and zz >= self.pos[2] - 0.5) or (not down and zz <= self.pos[2] + 0.5):
                continue
            self._run(Segment(self.pos, np.array([x, y, zz]), a, a, o, o, label, vmax=v, **kw))

    def move_item(self, item_id: str, tx: float, ty: float, label: str):
        it = self.items[item_id]
        self.traj.marks.append((self.traj.t[-1] if self.traj.t else 0.0, label))
        # --- greifen
        top_gap = GEOM.housing_above_grip - (it.height - it.grasp_h)
        if top_gap < FINE_CLEAR:
            raise PlanningError(f"{label}: {item_id} wuerde oben ans Greifergehaeuse stossen "
                                f"({top_gap:.1f} mm) - hoeher greifen")
        z_grip = it.z0 + it.grasp_h
        h_open = self.approach_half_open(it)
        a_pick, d_pick = self.best_close_angle(it.x, it.y, z_grip, h_open, skip={item_id},
                                                 allowed=it.close_dirs)
        if d_pick < FINE_CLEAR:
            raise PlanningError(f"{label}: zu wenig Platz fuer die Finger an {item_id} ({d_pick:.1f} mm)")
        z_t = self.travel(np.array([it.x, it.y, z_grip]), a_pick, h_open, label)
        a_pick = self.ang  # gleiche Richtung, ggf. um 180 Grad versetzt (Drehrichtung des Rollens)
        fine = dict(ignore=frozenset({item_id}), min_clear=FINE_CLEAR)
        self._vertical(z_grip, z_grip + SLOW_ZONE, label + ": absenken", **fine)
        h_closed = max(GEOM.grip_half_min, it.grasp_d / 2 - SQUEEZE)
        self._run(Segment(self.pos, self.pos.copy(), a_pick, a_pick, h_open, h_closed,
                          label + ": greifen", t_min=0.35, events=[("attach", item_id)], **fine))
        # Greifkontrolle kurz nach Beginn des Anhebens (Position/Last des Greiferservos)
        self.traj.events.append((self.traj.t[-1] + GRIP_CHECK_DELAY, "check_grip", item_id))
        self.held = item_id
        self._vertical(z_t, z_grip + SLOW_ZONE, label + ": anheben", held=item_id, **fine)
        # --- absetzen
        z_place = BOARD.z + it.grasp_h + PLACE_GAP
        a_place, d_place = self.best_close_angle(tx, ty, z_place, h_closed, skip={item_id},
                                                   allowed=it.close_dirs)
        if d_place < FINE_CLEAR:
            raise PlanningError(f"{label}: Zielfeld zu eng ({d_place:.1f} mm)")
        self.travel(np.array([tx, ty, z_place]), a_place, h_closed, label)
        a_place = self.ang
        self._vertical(z_place, z_place + SLOW_ZONE, label + ": absetzen", held=item_id,
                       ignore=frozenset({item_id}), min_clear=PLACE_GAP * 0.5)
        self._run(Segment(self.pos, self.pos.copy(), a_place, a_place, h_closed, h_open,
                          label + ": loslassen", t_min=0.3, events=[("detach", item_id)], **fine))
        self.held = None
        self.released = item_id
        self.items[item_id] = replace(it, x=tx, y=ty, z0=BOARD.z)

    def park(self, xyz=(170.0, 0.0, BOARD.z + 230.0), label="Parkposition"):
        target = np.array(xyz, dtype=float)
        self.travel(np.array([target[0], target[1], self.pos[2]]), 0.0, GEOM.grip_half_max * 0.6, label)
        if abs(self.pos[2] - target[2]) > 0.5:
            self._run(Segment(self.pos, target, self.ang, self.ang, self.open, self.open, label,
                              vmax=CART_VMAX_VERT, min_clear=SAFETY))


class _TooClose(Exception):
    def __init__(self, label, worst):
        super().__init__(f"{label}: {worst[0]:.1f} mm ({worst[1]})")

