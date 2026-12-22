"""Spielen gegen den Roboter: Brett scannen, Zug des Menschen erkennen, Gegenzug.

Ablauf einer Partie (die App fuehrt durch):

  1. ``play {robot: "b", level: 5}``      Seite und Staerke des Roboters (ohne Fahrt)
  2. ``reference``                        Arm faehrt beide Scanposen ab, merkt sich das Brett
                                          (spielt der Roboter Weiss, zieht er stattdessen gleich:
                                          ``robot_move``)
  3. Mensch zieht am echten Brett
  4. ``detect``                           Scan, Vergleich mit der Referenz -> Zugvorschlag
                                          (der Arm aendert nichts am Figurenstand)
  5. ``human_move {move, reply: true}``   Bediener bestaetigt/korrigiert den Zug in der App;
                                          mit ``reply`` zieht der Roboter direkt danach
  6. ``robot_move``                       Gegenzug ausfuehren, neue Referenz scannen, parken

Der Zug wird nie allein aus dem Bild uebernommen: die App zeigt den Vorschlag (mit Alternativen)
und erst ``human_move`` aendert den Figurenstand. Ein falsch erkannter Zug wuerde sonst
den Arm spaeter an eine leere Stelle greifen lassen.
"""
from __future__ import annotations

import copy
import time

import chess
import numpy as np

from arm.config import BOARD
from arm.pick_place import CART_VMAX_VERT, SAFETY
from arm.trajectory import Segment

from .errors import CommandError

SETTLE_S = 0.5             # nach der Fahrt warten, bis Arm und Kamerabild ruhig sind (echte Hardware)
STILL_MAX = 4.0            # mittlere Grauwertaenderung zweier Bilder, ab der "Bewegung im Bild" gilt
STILL_TRIES = 8


class PlayMixin:
    """Wird in ``RobotService`` eingemischt (braucht dessen Planer, Tisch, Kamera)."""

    def _play_init(self):
        self.camera = None              # setzt der Server
        self._vision = None
        self.ref_scan = None
        self._last_scan = None
        self.guess: dict | None = None
        self.play_cfg: dict | None = None
        self._engine = None
        self.view_seq = 0
        self.view_jpeg: bytes | None = None
        self._sim_over: dict[str, tuple[float, float, float]] = {}

    # ---------------------------------------------------------------- Hilfen
    def _vis(self):
        if self._vision is None:
            try:
                from vision.board import BoardVision
            except ImportError:
                raise CommandError("Bildverarbeitung braucht opencv: pip install opencv-python-headless")
            self._vision = BoardVision()
        return self._vision

    def _engine_get(self):
        if self._engine is None:
            from games.chess.engine import make_engine
            self._engine = make_engine()
        return self._engine

    def _play_close(self):
        if self._engine is not None:
            self._engine.close()

    def _publish_view(self, img):
        from vision.board import encode_jpeg
        jpeg = encode_jpeg(img, 82)
        with self._lock:
            self.view_jpeg = jpeg
            self.view_seq += 1

    def _goto_scan_view(self, name: str, xyz):
        from vision.scan import SCAN_CLOSE_ANGLE, SCAN_HALF_OPEN
        p = self.planner
        target = np.array(xyz, dtype=float)

        def plan():
            p.travel(np.array([target[0], target[1], max(p.pos[2], target[2] - 1.0)]),
                     SCAN_CLOSE_ANGLE, SCAN_HALF_OPEN, f"Scan {name}")
            if abs(p.pos[2] - target[2]) > 0.5:
                p._run(Segment(p.pos, target, p.ang, p.ang, p.open, p.open, f"Scan {name}",
                               vmax=CART_VMAX_VERT, min_clear=SAFETY))
        self._plan_and_run(f"Scan {name}", plan)

    def _grab_still(self):
        """Ein ruhiges Bild: zwei Aufnahmen kurz nacheinander duerfen sich kaum unterscheiden
        (sonst ist eine Hand ueber dem Brett oder der Arm schwingt noch)."""
        from vision.board import frame_difference
        if self.camera is None or not hasattr(self.camera, "frame"):
            raise CommandError("keine Kamera")
        if not self.sim:
            time.sleep(SETTLE_S)
        prev = self.camera.frame()
        for _ in range(STILL_TRIES):
            if prev is None:
                time.sleep(0.3)
                prev = self.camera.frame()
                continue
            if self.sim:
                return prev
            time.sleep(0.25)
            cur = self.camera.frame()
            if cur is not None and frame_difference(prev, cur) < STILL_MAX:
                return cur
            prev = cur
        raise CommandError("Kein ruhiges Kamerabild - Hand vom Brett nehmen und nochmal")

    def _scan_board(self):
        from vision.scan import SCAN_HALF_OPEN, SCAN_VIEWS, Scan, VisionError, make_view
        self._require()
        bv = self._vis()
        scan = Scan(fen=self.table.board.fen())
        for name, xyz in SCAN_VIEWS:
            self._goto_scan_view(name, xyz)
            img = self._grab_still()
            with self._lock:
                q = self._q_live.copy()
            try:
                scan.views[name] = make_view(bv, name, img, q, SCAN_HALF_OPEN)
            except VisionError as e:
                raise CommandError(str(e))
        return scan

    def _ref_ok(self) -> bool:
        return self.ref_scan is not None and self.ref_scan.fen == self.table.board.fen()

    # ---------------------------------------------------------------- Befehle
    def _cmd_look(self):
        """Draufsicht aus dem aktuellen Kamerabild, ohne Fahrt (Marker muessen sichtbar sein)."""
        bv = self._vis()
        img = self._grab_still()
        top, det = bv.topview(img)
        if top is None:
            raise CommandError("Brett nicht gefunden: Marker nicht im Bild (Scanpose anfahren?)")
        self._publish_view(bv.annotate(top, label="Draufsicht"))
        return dict(markers=det.ids, rms_mm=round(det.rms_mm, 2))

    def _cmd_reference(self, park: bool = True):
        """Brett scannen und als Ausgangsstand fuer die Zugerkennung merken."""
        from vision.scan import composite
        if self.planner.held:
            raise CommandError("Greifer haelt eine Figur")
        scan = self._scan_board()
        self.ref_scan = scan
        self.guess = None
        self._publish_view(self._vis().annotate(composite(scan), label="Referenz"))
        if park:
            self._cmd_park()
        self.on_event("info", "Brett gemerkt (Referenz fuer die Zugerkennung)")
        return scan.info()

    def _cmd_detect(self, park: bool = False):
        """Zug des Menschen aus dem Bild erkennen. Aendert den Figurenstand nicht."""
        from vision.moves import guess_move
        from vision.scan import compare, composite
        if not self._ref_ok():
            raise CommandError("Keine aktuelle Referenz - erst 'Brett merken' (vor dem Zug)")
        if self.table.board.is_game_over():
            raise CommandError("Partie ist beendet")
        scan = self._scan_board()
        bv = self._vis()
        change, visible = compare(bv, self.ref_scan, scan)
        g = guess_move(self.table.board, change)
        res = g.to_json()
        res["blind"] = [chess.square_name(chess.square(f, r)) for f in range(8) for r in range(8)
                        if visible[f, r] < 0.9]
        hl = []
        if g.move:
            hl = [chess.square_name(g.move.from_square), chess.square_name(g.move.to_square)]
        self._publish_view(bv.annotate(composite(scan), change, hl,
                                       label=f"erkannt: {g.san}" if g.san else "kein Zug erkannt"))
        self._last_scan = scan
        self.guess = dict(res, fen=self.table.board.fen(), ts=time.time())
        if park:
            self._cmd_park()
        if g.move:
            self.on_event("info", f"Erkannt: {g.san} (Sicherheit {100 * g.confidence:.0f} %) - bitte bestaetigen")
        else:
            self.on_event("warn", f"Kein Zug erkannt: {g.reason}")
        return res

    def _cmd_human_move(self, move: str, reply: bool = False):
        """Zug des Menschen uebernehmen (bestaetigt oder von Hand eingegeben). Keine Fahrt."""
        if self.fault:
            raise CommandError("Erst den Stoerfall klaeren")
        if self.replay:
            raise CommandError("Waehrend des Replays nicht moeglich")
        if self.planner.held:
            raise CommandError("Greifer haelt eine Figur")
        mv = self._parse_move(move)
        b = self.table.board
        san = b.san(mv)
        num = f"{b.fullmove_number}{'.' if b.turn == chess.WHITE else '...'}"
        fen_before = b.fen()
        acts = self.table.actions_for(mv)
        notes = []
        for act in acts:
            it = self.planner.items[act.item_id]
            it.x, it.y = float(act.to[0]), float(act.to[1])
            if abs(act.to[1]) > 4 * BOARD.square + 10 and "abräumen" in act.text:
                notes.append(f"geschlagene Figur in die Ablage stellen (Platz {act.to[0]:.0f}/{act.to[1]:+.0f} mm)")
        if mv.promotion:
            notes.append("Bauer in die Ablage, neue Figur aus der Reserve aufs Feld")
        for act in acts:
            self._sim_over.pop(act.item_id, None)
        if self._last_scan is not None and self.guess and self.guess.get("fen") == fen_before:
            self._last_scan.fen = self.table.board.fen()     # Scan nach dem Zug = neue Referenz
            self.ref_scan = self._last_scan
        self._last_scan = None
        self.guess = None
        with self._lock:
            self._disp = self._items_display()
        self._update_board_info()
        self.on_event("info", f"Zug von Ihnen: {num} {san}" + (" - " + "; ".join(notes) if notes else ""))
        out = dict(san=san, fen=self.table.board.fen(), notes=notes)
        if reply and self.play_cfg and self._robot_to_move() and not self.table.board.is_game_over():
            out["reply"] = self._cmd_robot_move()
        return out

    def _robot_to_move(self) -> bool:
        cfg = self.play_cfg
        if not cfg:
            return False
        return (cfg["robot"] == "w") == (self.table.board.turn == chess.WHITE)

    def _cmd_robot_move(self, move: str | None = None):
        """Gegenzug: Engine (oder ``move``) ausfuehren, danach neue Referenz scannen und parken."""
        self._require()
        if self.replay:
            raise CommandError("Waehrend des Replays keine eigenen Zuege")
        b = self.table.board
        if b.is_game_over():
            raise CommandError(f"Partie ist beendet ({b.result()})")
        level = int((self.play_cfg or {}).get("level", 5))
        if move:
            mv = self._parse_move(move)
        else:
            with self._lock:
                self._job = dict(name="Roboter denkt", step=self._engine_get().name, progress=0.0, eta=None)
            mv = self._engine_get().choose(b, level)
        san = self._do_move(mv, park=False)
        out = dict(san=san, fen=self.table.board.fen())
        if self.table.board.is_game_over():
            self._cmd_park()
            out["result"] = self.table.board.result()
            self.on_event("info", f"Partie beendet: {out['result']}")
            return out
        try:
            self._cmd_reference(park=True)
            out["reference"] = True
        except CommandError as e:          # Zug ist gemacht; ohne Bild geht es per Hand weiter
            out["reference"] = False
            self.on_event("warn", f"Brett nach dem Zug nicht gescannt: {e}")
            try:
                self._cmd_park()
            except CommandError:
                pass
        return out

    def _imm_play(self, args):
        robot = args.get("robot")
        if robot in (None, "", "off"):
            self.play_cfg = None
            self.on_event("info", "Spielmodus aus")
            return dict(play=None)
        if robot not in ("w", "b"):
            raise CommandError("robot: 'w' oder 'b'")
        from games.chess.engine import LEVEL_MAX, LEVEL_MIN
        level = int(args.get("level", 5))
        level = max(LEVEL_MIN, min(LEVEL_MAX, level))
        self.play_cfg = dict(robot=robot, level=level)
        name = self._engine_get().name
        self.on_event("info", f"Spiel gegen den Roboter: Roboter {'Weiss' if robot == 'w' else 'Schwarz'}, "
                              f"Stufe {level} ({name})")
        return dict(play=self.play_cfg, engine=name)

    def _imm_sim_human(self, move: str):
        """Simulation: Figuren im Bild umstellen, als haette ein Mensch gezogen (Planer bleibt)."""
        if self._busy:
            raise CommandError("Arm ist beschaeftigt")
        mv = self._parse_move(move)
        t = copy.deepcopy(self.table)
        for act in t.actions_for(mv):
            it = self.planner.items[act.item_id]
            self._sim_over[act.item_id] = (float(act.to[0]), float(act.to[1]), float(it.z0))
        with self._lock:
            self._disp = self._items_display()
        self.on_event("info", f"Simulation: Mensch zieht {self.table.board.san(mv)} (nur im Bild)")
        return dict(sim_human=mv.uci())

    def _vision_state(self) -> dict:
        ok = self._vision is not None or _cv2_available()
        ref = None
        if self.ref_scan is not None:
            ref = dict(self.ref_scan.info(), current=self._ref_ok())
            ref.pop("fen", None)
        return dict(available=ok, ref=ref, guess=self.guess, play=self.play_cfg,
                    robot_to_move=self._robot_to_move() if self.play_cfg else None,
                    engine=self._engine.name if self._engine else None, view_seq=self.view_seq,
                    sim_pending=sorted(self._sim_over) if self._sim_over else [])


def _cv2_available() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except ImportError:
        return False
