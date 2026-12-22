"""Robot-Service: besitzt den Arm (Servo-Bus) exklusiv in einem Worker-Thread.

Jeder Befehl der App wird hier geprueft, mit dem vorhandenen Planer (Kollisionspruefung jeder
Pose im 20-ms-Raster) geplant und erst dann gefahren. Der Bus wird nur aus dem Worker-Thread
angesprochen (Halbduplex: zwei gleichzeitige Zugriffe wuerden Pakete zerstoeren).

Sicherheit:
  - ``stop()`` wirkt sofort (auch waehrend einer Fahrt): Arm haelt an der Ist-Position.
  - Watchdog: Waehrend einer Fahrt muss die steuernde App regelmaessig ein Lebenszeichen
    schicken (``controller_alive``), sonst haelt der Arm an.
  - Wird ein Schachzug unterbrochen, ist der Figurenstand unklar: Bis der Bediener entscheidet
    (``resolve``: Zug fertig von Hand / zurueckgestellt), sind nur Greifer oeffnen, senkrecht
    hochfahren und Drehmoment aus erlaubt.
  - Am echten Arm nur mit Kalibrierdatei (wie ``replay --run``); Tempo hoechstens 1,0.
"""
from __future__ import annotations

import concurrent.futures
import copy
import math
import queue
import threading
import time
from pathlib import Path

import chess
import chess.pgn
import numpy as np

from arm.collision import pose_clearance
from arm.config import BOARD, CALIB_FILE, GEOM, JOINT_VMAX_DEG_S, JOINTS, REPO_ROOT, Calibration
from arm.hardware import Arm, SafetyStop, check_voltage, rail_summary
from arm.servo_bus import error_names
from arm.kinematics import DOWN, forward, inverse
from arm.pick_place import PickPlacePlanner, PlanningError, _TooClose
from arm.trajectory import DT, Segment, Trajectory, min_jerk
from games.chess.board import square_xy
from games.chess.move_planner import ChessTable

from .errors import CommandError  # noqa: F401  (von hier importiert: server, Tests)
from .play import PlayMixin

PARK = (170.0, 0.0, BOARD.z + 230.0)    # wie PickPlacePlanner.park
SCAN = (340.0, 0.0, BOARD.z + 320.0)    # Greifpunkt ueber Brettmitte, Kamera sieht das Brett
HOVER_ABOVE = 15.0                      # mm Fingerspitzen ueber Figur/Brett beim Hinfahren
JOG_MAX = 50.0                          # mm je Tippschritt
JOG_ROT_MAX = 45.0                      # Grad je Tippschritt
JOG_VMAX = 60.0                         # mm/s im Tippbetrieb
MIN_FINGER_Z = 3.0                      # mm Fingerspitzen ueber dem Brett (Tippbetrieb)
CLEAR_ABOVE = 5.0                       # mm Fingerspitzen ueber den Figuren, bevor ein Stoerfall schliesst
APPROACH_CLEAR = 5.0                    # mm Mindestabstand bei der Anfahrt nach dem Einschalten
SPEED_MIN, SPEED_MAX = 0.1, 1.0
GAMES_DIR = REPO_ROOT / "games"


class _NotStarted(Exception):
    """Fahrt wurde vor dem ersten Takt verhindert (Stopp/Watchdog) - es hat sich nichts bewegt."""


class _Interrupted(Exception):
    """Fahrt wurde unterwegs angehalten - Arm steht irgendwo auf der Bahn."""


class TelemetryBus:
    """Reicht alle Aufrufe an den Bus durch und merkt sich die zuletzt gelesenen Werte.
    Die Telemetrie liest nur diesen Zwischenspeicher, nie selbst vom Bus."""

    def __init__(self, bus):
        self._bus = bus
        self.status_cache: dict[int, tuple] = {}
        self.pos_cache: dict[int, int] = {}

    def __getattr__(self, name):
        return getattr(self._bus, name)

    def status(self, i):
        st = self._bus.status(i)
        self.status_cache[i] = (st, time.monotonic())
        self.pos_cache[i] = st.position
        return st

    def position(self, i):
        p = self._bus.position(i)
        self.pos_cache[i] = p
        return p


def list_games(games_dir: Path = GAMES_DIR) -> list[dict]:
    out = []
    for f in sorted(games_dir.glob("*.pgn")):
        try:
            with open(f, encoding="utf-8") as fh:
                g = chess.pgn.read_game(fh)
            if g is None:
                continue
            h = g.headers
            out.append(dict(file=f.name, white=h.get("White", "?"), black=h.get("Black", "?"),
                            date=h.get("Date", ""), event=h.get("Event", ""),
                            plies=sum(1 for _ in g.mainline_moves())))
        except Exception:  # kaputte Datei: nicht anbieten
            continue
    return out


class RobotService(PlayMixin):
    POLL_S = 0.5           # Telemetrie im Leerlauf (Positionen; Status jede Sekunde)

    def __init__(self, bus, cal: Calibration | None = None, *, sim: bool = False,
                 time_scale: float = 1.0, games_dir: Path = GAMES_DIR, on_event=None):
        self.cal = cal or Calibration.load()
        self.bus = TelemetryBus(bus)
        self.arm = Arm(self.bus, self.cal)
        self.sim = sim
        self.time_scale = float(time_scale) if sim else 1.0   # Zeitraffer nur in der Simulation
        self.games_dir = Path(games_dir)
        self.games = list_games(self.games_dir)
        self.on_event = on_event or (lambda level, text: None)
        self.controller_alive = lambda: True                  # setzt der Server

        self.table = ChessTable()
        self.planner = PickPlacePlanner(self.table.items, start=PARK)
        self.speed = 0.5
        self.torque = False
        self.fault: dict | None = None
        self._fault_snap = None
        self.replay: dict | None = None
        self._replay_next = threading.Event()
        self.sim_miss_next = False          # Simulation: naechster Griff geht daneben
        self.last_grip: dict | None = None

        self._lock = threading.Lock()
        self._q: queue.Queue = queue.Queue()
        self._busy = False
        self._job: dict | None = None
        self._stop_evt = threading.Event()
        self._stop_reason = ""
        self._quit = False
        self._bus_ok = True
        self._last_status = 0.0
        self._power_warned: set[str] = set()

        self._q_live = np.zeros(6)
        self._half_live = self.planner.open
        self._pose: dict = {}
        self._held_live: str | None = None
        self._play_init()
        self._disp = self._items_display()
        self._board_info: dict = {}
        self._update_board_info()
        self._thread = threading.Thread(target=self._loop, name="robot", daemon=True)

    # ================================================================ Lebenszyklus
    def start(self):
        self._thread.start()
        return self

    def close(self):
        self.stop("Server beendet")
        self._quit = True
        self._q.put(None)
        self._thread.join(timeout=5)
        self._play_close()
        try:
            if self.torque:
                self.arm.hold()
        finally:
            self.bus.close()

    # ================================================================ Befehle (aus jedem Thread)
    IMMEDIATE = {"stop", "speed", "replay_next", "replay_pause", "sim", "play"}
    QUEUED = {"enable", "disable", "park", "scan", "hover", "jog", "grip", "move", "new_game",
              "resolve", "replay", "look", "reference", "detect", "human_move", "robot_move"}

    def submit(self, name: str, args: dict | None = None) -> concurrent.futures.Future:
        """Befehl abgeben. Liefert ein Future mit dict-Ergebnis oder CommandError."""
        args = dict(args or {})
        fut: concurrent.futures.Future = concurrent.futures.Future()
        try:
            if name in self.IMMEDIATE:
                fut.set_result(self._immediate(name, args) or {})
                return fut
            if name not in self.QUEUED:
                raise CommandError(f"unbekannter Befehl: {name}")
            with self._lock:
                if self._busy:
                    raise CommandError("Arm ist beschaeftigt - warten oder Stopp")
                self._busy = True
                self._stop_evt.clear()
            self._q.put((name, args, fut))
        except CommandError as e:
            if not fut.done():
                fut.set_exception(e)
        return fut

    def stop(self, reason: str = "Stopp"):
        self._stop_reason = reason
        self._stop_evt.set()
        self._replay_next.set()      # wartendes Replay aufwecken
        busy = self._busy
        self.on_event("warn", f"STOPP: {reason}" if busy else f"Stopp ({reason}) - Arm stand bereits")

    def _immediate(self, name, args):
        if name == "stop":
            self.stop(str(args.get("reason") or "Stopp-Taste"))
        elif name == "speed":
            v = float(args.get("value", self.speed))
            if not math.isfinite(v):
                raise CommandError("ungueltiges Tempo")
            with self._lock:
                self.speed = min(SPEED_MAX, max(SPEED_MIN, v))
            return dict(speed=self.speed)
        elif name == "replay_next":
            if not self.replay or not self.replay.get("waiting"):
                raise CommandError("Replay wartet gerade nicht")
            self._replay_next.set()
        elif name == "sim":
            if not self.sim:
                raise CommandError("nur in der Simulation")
            if "human_move" in args:
                return self._imm_sim_human(str(args["human_move"]))
            if "miss_grip" in args:
                self.sim_miss_next = bool(args["miss_grip"])
                self.on_event("info", "Simulation: naechster Griff geht daneben" if self.sim_miss_next
                              else "Simulation: Griffe normal")
            return dict(miss_grip=self.sim_miss_next)
        elif name == "play":
            return self._imm_play(args)
        elif name == "replay_pause":
            if not self.replay:
                raise CommandError("kein Replay aktiv")
            with self._lock:
                self.replay["step"] = bool(args.get("on", True))
            if not self.replay["step"]:
                self._replay_next.set()
        return None

    # ================================================================ Worker
    def _loop(self):
        while not self._quit:
            try:
                item = self._q.get(timeout=self.POLL_S)
            except queue.Empty:
                self._poll()
                continue
            if item is None:
                break
            name, args, fut = item
            try:
                res = getattr(self, f"_cmd_{name}")(**args)
                fut.set_result(res or {})
            except CommandError as e:
                fut.set_exception(e)
            except TypeError as e:          # falsche/fehlende Argumente
                fut.set_exception(CommandError(f"{name}: ungueltige Argumente ({e})"))
            except Exception as e:          # Programmfehler: Arm anhalten, Meldung weitergeben
                self._safe_hold()
                fut.set_exception(CommandError(f"{name}: interner Fehler: {e!r}"))
            finally:
                with self._lock:
                    self._busy = False
                    self._job = None
                self._stop_evt.clear()

    def _poll(self):
        """Leerlauf: Positionen lesen (bei Drehmoment aus bewegt man den Arm evtl. von Hand)."""
        try:
            now = time.monotonic()
            if now - self._last_status > 1.0:
                stats = {i: self.bus.status(i) for i in self.arm.ids}
                self._last_status = now
                self._check_power_idle(stats)
            joints = self.arm.read_joints()
            q = np.array([float(np.mean(joints[j])) if j in joints else 0.0 for j in JOINTS])
            if not self.torque:
                q[3] = 0.0
                self._set_pose(q, self._gripper_half_open() or self._half_live)
            if not self._bus_ok:
                self._bus_ok = True
                self.on_event("info", "Servo-Bus antwortet wieder")
        except Exception as e:
            if self._bus_ok:
                self._bus_ok = False
                self.on_event("error", f"Servo-Bus: {e}")

    def _check_power_idle(self, stats):
        """Im Stillstand: Spannungs- und Fehlermeldungen einmal je Ursache melden."""
        now_bad = set()
        for i, st in stats.items():
            spec = self.arm.spec_by_id.get(i)
            msg = check_voltage(spec, st.voltage) if spec else None
            if msg:
                now_bad.add(f"v{i}")
                if f"v{i}" not in self._power_warned:
                    self.on_event("error", msg)
            names = error_names(st.error)
            if names:
                now_bad.add(f"e{i}")
                if f"e{i}" not in self._power_warned:
                    self.on_event("warn", f"Servo {i} meldet: {'/'.join(names)}")
        for r in rail_summary(self.cal.servos, stats):
            if r["low"]:
                now_bad.add("low" + r["name"])
                if "low" + r["name"] not in self._power_warned:
                    self.on_event("warn", f"{r['name']}-Versorgung niedrig: {r['volt']:.1f} V ({r['source']})")
        self._power_warned = now_bad

    # ================================================================ Fahren
    def _execute(self, label: str):
        """Faehrt die im Planer gesammelte Bahn ab und leert sie danach."""
        tr = self.planner.traj
        self.planner.traj = Trajectory()
        if len(tr.t) < 2:
            return
        if self._stop_evt.is_set():
            raise _NotStarted(f"angehalten ({self._stop_reason})")
        if not self.controller_alive():
            raise _NotStarted("keine Verbindung zur steuernden App")
        t, q, grip = tr.as_arrays()
        labels, lab = tr.labels, tr.label
        events = sorted(tr.events, key=lambda e: e[0])
        ev = [0]
        n = len(t)
        scale = self.speed * self.time_scale

        def tick(i):
            if self._stop_evt.is_set():
                raise SafetyStop(self._stop_reason or "Stopp")
            if not self.controller_alive():
                raise SafetyStop("Verbindung zur steuernden App verloren")
            while ev[0] < len(events) and events[ev[0]][0] <= t[i] + 1e-9:
                _, kind, pid = events[ev[0]]
                ev[0] += 1
                self._apply_event(kind, pid, q[i])
            if i % 3 == 0 or i == n - 1:
                self._set_pose(q[i], grip[i])
                with self._lock:
                    self._job = dict(name=label, step=labels[lab[i]], progress=round(i / (n - 1), 3),
                                     eta=round(float(t[-1] - t[i]) / scale, 1))

        try:
            self.arm.play((t - t[0]) / scale, q, grip, on_tick=tick)
        except SafetyStop as e:          # play() hat bereits angehalten
            self._resync_from_arm()
            raise _Interrupted(str(e))
        except Exception as e:           # z. B. Ticks ausserhalb 0..4095, Busfehler
            self._safe_hold()
            self._resync_from_arm()
            raise _Interrupted(f"Fehler: {e}")
        self._set_pose(q[-1], grip[-1])
        self._held_live = None
        self._disp = self._items_display()

    def _plan_and_run(self, label: str, plan, chess_move: str | None = None):
        """Planen (bei Fehler alles zuruecksetzen), dann fahren. ``chess_move``: bei einer
        Unterbrechung den Stoerfall 'Figurenstand unklar' setzen."""
        before = copy.deepcopy((self.table, self.planner))
        with self._lock:
            self._job = dict(name=label, step="plane ...", progress=0.0, eta=None)
        try:
            plan()
        except (PlanningError, _TooClose, ValueError, RuntimeError) as e:
            self.table, self.planner = before
            raise CommandError(f"{label}: nicht sicher fahrbar - {e}")
        try:
            self._execute(label)
        except _NotStarted as e:
            self.table, self.planner = before
            raise CommandError(f"{label}: nicht gestartet - {e}")
        except _Interrupted as e:
            if chess_move:
                self.fault = dict(kind="move", move=chess_move,
                                  text=f"{chess_move} wurde unterbrochen ({e}). Figurenstand pruefen.")
                self._fault_snap = before
                self.on_event("error", self.fault["text"])
            raise CommandError(f"{label}: angehalten - {e}")
        finally:
            self._update_board_info()

    def _safe_hold(self):
        try:
            if self.torque:
                self.arm.hold()
        except Exception:
            pass

    def _require(self, torque=True, no_fault=True):
        if torque and not self.torque:
            raise CommandError("Drehmoment ist aus - erst 'Einschalten'")
        if no_fault and self.fault:
            raise CommandError("Erst den Stoerfall klaeren: " + self.fault["text"])

    # ================================================================ Befehle (Worker-Thread)
    def _cmd_enable(self):
        if self.torque:
            raise CommandError("Drehmoment ist schon an")
        if not self.sim and not CALIB_FILE.exists():
            raise CommandError("Keine Servo-Kalibrierung - erst `python -m arm.calibrate direction` und `zero`")
        try:
            self.arm.enable()
        except Exception as e:
            raise CommandError(f"Einschalten fehlgeschlagen: {e}")
        self.torque = True
        self.on_event("warn", "Drehmoment EIN")
        # Anfahrt in die Parkposition im Gelenkraum: vorher jede 5. Pose gegen Figuren pruefen
        joints = self.arm.read_joints()
        q0 = np.array([float(np.mean(joints[j])) if j in joints else 0.0 for j in JOINTS])
        p = self.planner
        q1 = inverse(*PARK, DOWN, 0.0)
        vmax = np.radians([JOINT_VMAX_DEG_S[j] for j in JOINTS]) * 0.4
        T = max(3.0, float(np.max(np.abs(q1 - q0) * 1.875 / vmax)))
        n = int(T / DT) + 1
        s = min_jerk(np.linspace(0.0, 1.0, n))
        qs = q0[None, :] + s[:, None] * (q1 - q0)[None, :]
        obst = {k: it.shape() for k, it in p.items.items()}
        half = GEOM.grip_half_max * 0.6
        for i in range(0, n, 5):
            qc = qs[i].copy()
            qc[3] = 0.0
            c = pose_clearance(qc, half, obst)
            if c.distance < APPROACH_CLEAR:
                self.arm.disable()
                self.torque = False
                raise CommandError(f"Anfahrt in die Parkposition waere zu knapp ({c.distance:.0f} mm, "
                                   f"{c.what}). Arm von Hand hoch ueber das Brett stellen, dann erneut.")
        p.pos, p.ang, p.open, p.roll = np.array(PARK, dtype=float), 0.0, half, float(q1[5])
        tr = Trajectory()
        tr.append_samples(np.arange(n) * DT, qs, np.full(n, half), "Anfahrt Parkposition")
        p.traj = tr
        try:
            self._execute("Anfahrt Parkposition")
        except (_NotStarted, _Interrupted) as e:
            raise CommandError(f"Anfahrt angehalten - {e}")
        return dict(torque=True)

    def _cmd_disable(self):
        try:
            self.arm.disable()
        finally:
            self.torque = False
        self.on_event("warn", "Drehmoment AUS")
        return dict(torque=False)

    def _cmd_park(self):
        self._require()
        self._plan_and_run("Parkposition", lambda: self.planner.park(PARK))

    def _cmd_scan(self):
        self._require()
        self._plan_and_run("Scanpose", lambda: self.planner.park(SCAN, label="Scanpose"))

    def _cmd_hover(self, square: str):
        self._require()
        try:
            sq = chess.parse_square(square)
        except ValueError:
            raise CommandError(f"unbekanntes Feld: {square}")
        x, y = square_xy(sq)
        p = self.planner
        top = BOARD.z
        for it in p.items.values():
            if math.hypot(it.x - x, it.y - y) < BOARD.square / 2:
                top = max(top, it.z0 + it.height)
        z = top + HOVER_ABOVE + GEOM.finger_below_grip

        def plan():
            z_t = p.travel(np.array([x, y, z]), p.ang, p.open, f"Feld {square}")
            if z_t > z + 0.5:
                p._vertical(z, z + 25.0, f"Feld {square}: absenken")
        self._plan_and_run(f"Ueber {square} fahren", plan)

    def _cmd_jog(self, dx=0.0, dy=0.0, dz=0.0, drot=0.0):
        self._require(no_fault=False)
        d = np.array([float(dx), float(dy), float(dz)])
        drot = float(drot)
        if not np.all(np.isfinite(d)) or not math.isfinite(drot):
            raise CommandError("ungueltiger Schritt")
        if np.any(np.abs(d) > JOG_MAX) or abs(drot) > JOG_ROT_MAX:
            raise CommandError(f"Schritt zu gross (max {JOG_MAX:.0f} mm / {JOG_ROT_MAX:.0f} Grad)")
        p = self.planner
        if self.fault and (d[0] or d[1] or d[2] < 0 or drot):
            raise CommandError("Im Stoerfall nur senkrecht nach oben")
        target = p.pos + d
        if target[2] - GEOM.finger_below_grip < BOARD.z + MIN_FINGER_Z:
            raise CommandError("So tief geht es nicht: Finger waeren am Brett")
        seg = Segment(p.pos.copy(), target, p.ang, p.ang + math.radians(drot), p.open, p.open,
                      "Tippbetrieb", vmax=JOG_VMAX, min_clear=MIN_FINGER_Z)
        self._plan_and_run("Tippbetrieb", lambda: p._run(seg, check=not self.fault))

    def _cmd_grip(self, width: float):
        self._require(no_fault=False)
        p = self.planner
        half = min(GEOM.grip_half_max, max(GEOM.grip_half_min, float(width) / 2.0))
        if self.fault and half < p.open:
            raise CommandError("Im Stoerfall nur oeffnen")
        seg = Segment(p.pos.copy(), p.pos.copy(), p.ang, p.ang, p.open, half, "Greifer",
                      t_min=0.3, min_clear=2.0)
        self._plan_and_run("Greifer", lambda: p._run(seg, check=not self.fault))
        return dict(width=round(2 * half, 1))

    def _parse_move(self, move: str) -> chess.Move:
        b = self.table.board
        s = str(move).strip()
        try:
            mv = chess.Move.from_uci(s.lower())
            pc = b.piece_at(mv.from_square)
            if (mv.promotion is None and pc and pc.piece_type == chess.PAWN
                    and chess.square_rank(mv.to_square) in (0, 7)):
                mv = chess.Move(mv.from_square, mv.to_square, chess.QUEEN)
        except (ValueError, chess.InvalidMoveError):
            try:
                mv = b.parse_san(s)
            except ValueError:
                raise CommandError(f"Zug nicht lesbar: {move}")
        if mv not in b.legal_moves:
            raise CommandError(f"{move} ist in dieser Stellung nicht erlaubt")
        return mv

    def _do_move(self, mv: chess.Move, park: bool = True):
        san = self.table.board.san(mv)
        num = self.table.board.fullmove_number
        dots = "." if self.table.board.turn == chess.WHITE else "..."
        p = self.planner

        def plan():
            for act in self.table.actions_for(mv):
                p.move_item(act.item_id, act.to[0], act.to[1], act.text)
            if park:
                p.park(PARK)
        self._plan_and_run(f"{num}{dots} {san}", plan, chess_move=san)
        self.on_event("info", f"Zug ausgefuehrt: {num}{dots} {san}")
        return san

    def _cmd_move(self, move: str, park: bool = True):
        self._require()
        if self.replay:
            raise CommandError("Waehrend des Replays keine eigenen Zuege")
        mv = self._parse_move(move)
        return dict(san=self._do_move(mv, park=bool(park)), fen=self.table.board.fen())

    def _cmd_new_game(self, fen: str | None = None):
        """Figurenstand neu setzen (Bediener hat die Figuren so aufgestellt). Klaert auch einen
        Stoerfall."""
        if self.planner.held:
            raise CommandError("Greifer haelt noch eine Figur")
        try:
            board = chess.Board(fen) if fen else chess.Board()
        except ValueError as e:
            raise CommandError(f"FEN ungueltig: {e}")
        p = self.planner
        state = (p.pos.copy(), p.ang, p.open, p.roll)
        self.table = ChessTable(board)
        self.planner = PickPlacePlanner(self.table.items, start=PARK)
        self.planner.pos, self.planner.ang, self.planner.open, self.planner.roll = state
        self.fault, self._fault_snap, self._held_live = None, None, None
        self.ref_scan, self._last_scan, self.guess = None, None, None
        self._sim_over.clear()
        if self._fake() is not None:
            self._fake().grip_block = None
        self._disp = self._items_display()
        self._update_board_info()
        self.on_event("info", "Neue Stellung: " + ("Grundstellung" if not fen else fen))
        return dict(fen=board.fen())

    def _fingers_clear(self, items) -> float:
        """Abstand Fingerspitzen - hoechste Figur in der Naehe (mm, positiv = frei)."""
        x, y, z = self.planner.pos
        tip = z - GEOM.finger_below_grip
        tops = [it.z0 + it.height for it in items.values()
                if math.hypot(it.x - x, it.y - y) < it.base_r + GEOM.grip_half_max + GEOM.finger_depth + 10]
        return tip - max(tops, default=BOARD.z)

    def _cmd_resolve(self, choice: str):
        if not self.fault:
            raise CommandError("kein Stoerfall offen")
        if self.torque:
            self._resync_from_arm()
            # beide moeglichen Figurenstaende pruefen: der Arm muss ueber allem stehen
            gap = min(self._fingers_clear(self.planner.items), self._fingers_clear(self._fault_snap[1].items))
            if gap < CLEAR_ABOVE:
                raise CommandError(f"Erst freifahren: Finger stehen {max(0.0, -gap + CLEAR_ABOVE):.0f} mm zu tief "
                                   "zwischen den Figuren (Greifer auf, senkrecht hoch)")
        if choice == "undo":
            self.table, planner = self._fault_snap
            planner.pos, planner.ang, planner.open, planner.roll = (
                self.planner.pos, self.planner.ang, self.planner.open, self.planner.roll)
            self.planner = planner
            text = "Zug zurueckgenommen (Figuren stehen wie vor dem Zug)"
        elif choice == "done":
            text = "Zug als ausgefuehrt uebernommen (von Hand fertig gestellt)"
        else:
            raise CommandError("choice muss 'done' oder 'undo' sein")
        self.planner.held = None
        self.planner.released = None
        self.planner.traj = Trajectory()
        if self.torque:
            self._resync_from_arm()
        self.fault = None
        self._fault_snap = None
        self._held_live = None
        if self._fake() is not None:
            self._fake().grip_block = None
        self._disp = self._items_display()
        self._update_board_info()
        self.on_event("info", text)
        return dict(fen=self.table.board.fen())

    def _cmd_replay(self, game: str, step: bool = True):
        self._require()
        path = (self.games_dir / str(game)).resolve()
        if path.parent != self.games_dir.resolve() or path.suffix != ".pgn" or not path.exists():
            raise CommandError(f"Partie nicht gefunden: {game}")
        with open(path, encoding="utf-8") as fh:
            g = chess.pgn.read_game(fh)
        if g is None:
            raise CommandError("keine Partie in der Datei")
        moves = list(g.mainline_moves())
        if self.table.board.fen() != g.board().fen():
            raise CommandError("Replay startet nur aus der Anfangsstellung der Partie - erst 'Neue Partie'")
        h = g.headers
        with self._lock:
            self.replay = dict(game=path.name, title=f"{h.get('White', '?')} - {h.get('Black', '?')}",
                               ply=0, total=len(moves), step=bool(step), waiting=False, next=None)
        parked = True
        try:
            for i, mv in enumerate(moves):
                b = self.table.board
                label = f"{b.fullmove_number}{'.' if b.turn == chess.WHITE else '...'} {b.san(mv)}"
                with self._lock:
                    self.replay["next"] = label
                if self.replay["step"]:
                    if not parked:            # nicht mit den Fingern um eine Figur warten
                        self._plan_and_run("Parkposition", lambda: self.planner.park(PARK))
                        parked = True
                    self._replay_next.clear()
                    with self._lock:
                        self.replay["waiting"] = True
                    while not self._replay_next.wait(0.1):
                        pass
                    with self._lock:
                        self.replay["waiting"] = False
                    if self._stop_evt.is_set():
                        self.on_event("info", "Replay beendet")
                        return dict(ply=i)
                last = i == len(moves) - 1
                self._do_move(mv, park=last or self.replay["step"])
                parked = last or self.replay["step"]
                with self._lock:
                    self.replay["ply"] = i + 1
            self.on_event("info", f"Replay fertig: {len(moves)} Halbzuege")
            return dict(ply=len(moves))
        finally:
            with self._lock:
                self.replay = None

    # ================================================================ Zustand
    def _fake(self):
        """Der FakeBus hinter der Telemetrie (nur Simulation)."""
        b = getattr(self.bus, "_bus", None)
        return b if self.sim and hasattr(b, "grip_block") else None

    def _apply_event(self, kind, pid, q):
        if kind == "attach":
            self._held_live = pid
            fake = self._fake()
            it = self.planner.items.get(pid)
            if fake is not None and it is not None:
                if self.sim_miss_next:            # Figur rutscht weg: Finger schliessen ganz
                    self.sim_miss_next = False
                    fake.grip_block = None
                else:
                    fake.grip_block_dir = self.cal.gripper_dir
                    fake.grip_block = self.arm.gripper_ticks(it.grasp_d / 2)
        elif kind == "check_grip":
            it = self.planner.items.get(pid)
            if it is None:
                return
            from arm.pick_place import SQUEEZE
            cmd = max(GEOM.grip_half_min, it.grasp_d / 2 - SQUEEZE)
            res = self.arm.check_grip(cmd, it.grasp_d / 2)
            self.last_grip = dict(res, piece=pid, ts=time.time())
            if not res["ok"]:
                self._held_live = None
                raise SafetyStop(f"Figur nicht gegriffen ({pid}): Greifer {res['width']:.1f} mm statt "
                                 f"~{res['expected']:.0f} mm, Last {res['load']:.0f} %")
        elif kind == "detach":
            fake = self._fake()
            if fake is not None:
                fake.grip_block = None
            g = forward(q).grip
            it = self.planner.items.get(pid)
            if pid in self._disp and it is not None:
                d = self._disp[pid]
                d["x"], d["y"], d["z0"] = float(g[0]), float(g[1]), float(g[2] - it.grasp_h)
            self._held_live = None

    def _set_pose(self, q, half_open):
        q = np.asarray(q, dtype=float)
        try:
            f = forward(q)
            grip = [round(float(v), 1) for v in f.grip]
            ang = round(math.degrees(math.atan2(f.close_dir[1], f.close_dir[0])), 1)
        except Exception:
            grip, ang = None, None
        with self._lock:
            self._q_live = q.copy()
            self._half_live = float(half_open)
            if self._held_live and grip and self._held_live in self._disp:
                it = self.planner.items.get(self._held_live)
                if it is not None:
                    d = self._disp[self._held_live]
                    d["x"], d["y"], d["z0"] = grip[0], grip[1], grip[2] - it.grasp_h
            self._pose = dict(joints=[round(math.degrees(v), 1) for v in q], grip=grip,
                              close_deg=ang, width=round(2 * float(half_open), 1))

    def _resync_from_arm(self):
        """Planer auf die Ist-Pose setzen (nach einem Halt mitten auf der Bahn)."""
        try:
            joints = self.arm.read_joints()
        except Exception:
            return
        q = np.array([float(np.mean(joints[j])) if j in joints else 0.0 for j in JOINTS])
        q[3] = 0.0
        f = forward(q)
        p = self.planner
        p.pos = np.array(f.grip, dtype=float)
        p.roll = float(q[5])
        p.ang = math.atan2(f.close_dir[1], f.close_dir[0])
        half = self._gripper_half_open()
        if half is not None:
            p.open = half
        self._set_pose(q, p.open)

    def _gripper_half_open(self):
        specs = self.arm.by_joint.get("gripper", [])
        if not specs:
            return None
        ticks = self.bus.pos_cache.get(specs[0].id)
        if ticks is None:
            ticks = self.bus.position(specs[0].id)
        c = self.cal
        half = GEOM.grip_half_min + (ticks - c.gripper_closed_ticks) / (c.gripper_dir * c.gripper_ticks_per_mm)
        return float(min(GEOM.grip_half_max, max(GEOM.grip_half_min, half)))

    def _items_display(self) -> dict:
        out = {}
        for iid, it in self.planner.items.items():
            pc = self.table.piece_of.get(iid)
            if pc is None:
                continue
            x, y, z0 = self._sim_over.get(iid, (it.x, it.y, it.z0))   # Simulation: "Mensch" hat umgestellt
            out[iid] = dict(x=float(x), y=float(y), z0=float(z0), h=float(it.height),
                            r=float(it.base_r), type=pc.symbol().lower(), white=pc.color == chess.WHITE)
        return out

    def _update_board_info(self):
        b = self.table.board
        hist, tmp = [], b.root()
        for mv in b.move_stack:
            hist.append(tmp.san(mv))
            tmp.push(mv)
        info = dict(fen=b.fen(), turn="w" if b.turn == chess.WHITE else "b",
                    legal=[m.uci() for m in b.legal_moves], history=hist,
                    last=b.move_stack[-1].uci() if b.move_stack else None,
                    check=b.is_check(), over=b.is_game_over(),
                    result=b.result() if b.is_game_over() else None)
        with self._lock:
            self._board_info = info

    def snapshot(self) -> dict:
        """Zustand fuer die App (JSON-faehig). Aus jedem Thread aufrufbar."""
        now = time.monotonic()
        servos = []
        stats = {}
        for s in self.cal.servos:
            c = self.bus.status_cache.get(s.id)
            if c:
                st, ts = c
                stats[s.id] = st
                servos.append(dict(id=s.id, joint=s.joint, model=s.model, temp=st.temperature,
                                   volt=round(st.voltage, 1), load=round(abs(st.load) / 10.0, 1),
                                   amps=round(getattr(st, "current_ma", 0.0) / 1000.0, 2),
                                   err=error_names(getattr(st, "error", 0)), pos=st.position,
                                   age=round(now - ts, 1)))
            else:
                servos.append(dict(id=s.id, joint=s.joint, model=s.model, temp=None, volt=None, load=None,
                                   amps=None, err=[], pos=None, age=None))
        power = rail_summary(self.cal.servos, stats)
        with self._lock:
            return dict(
                mode="sim" if self.sim else "hardware",
                torque=self.torque, busy=self._busy, bus_ok=self._bus_ok,
                job=dict(self._job) if self._job else None,
                speed=self.speed, fault=dict(self.fault) if self.fault else None,
                pose=dict(self._pose), servos=servos, power=power, board=dict(self._board_info),
                grip=dict(self.last_grip) if self.last_grip else None,
                replay=dict(self.replay) if self.replay else None,
                vision=self._vision_state(),
            )

    def render_state(self):
        """Fuer die simulierte Kamera: Gelenkwinkel, halbe Oeffnung, Figuren (Kopie)."""
        with self._lock:
            return self._q_live.copy(), self._half_live, [dict(v, id=k) for k, v in self._disp.items()]
