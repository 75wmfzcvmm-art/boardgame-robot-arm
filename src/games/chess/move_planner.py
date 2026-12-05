"""Schachzug -> Folge von Umsetz-Aktionen fuer den Arm.

Sonderregeln:
  Schlagen      geschlagene Figur zuerst in die Ablage, dann die schlagende Figur ziehen
  Rochade       erst der Koenig, dann der Turm (so wie es die Regeln verlangen)
  en passant    der geschlagene Bauer steht NICHT auf dem Zielfeld -> von seinem Feld abraeumen
  Umwandlung    Bauer auf das Umwandlungsfeld ziehen, dann in die Ablage, dann die neue Figur
                aus der Ablage (oder aus der Reserve neben dem Brett) auf das Feld stellen
"""
from __future__ import annotations

from dataclasses import dataclass

import chess

from arm.pick_place import Item, PickPlacePlanner

from .board import graveyard_slots, make_item, square_xy


@dataclass
class Action:
    item_id: str
    to: tuple[float, float]
    text: str


class ChessTable:
    """Haelt den Zusammenhang Feld <-> physische Figur (mit fester ID) und die Ablageplaetze."""

    def __init__(self, board: chess.Board | None = None, spare_queens: bool = True):
        self.board = board.copy() if board else chess.Board()
        self.items: dict[str, Item] = {}
        self.on_square: dict[int, str] = {}
        self.piece_of: dict[str, chess.Piece] = {}
        self.free_slots = {c: graveyard_slots(c) for c in (chess.WHITE, chess.BLACK)}
        self.in_grave: dict[str, tuple[float, float]] = {}
        for sq, pc in self.board.piece_map().items():
            iid = f"{'w' if pc.color else 'b'}{pc.symbol().upper()}_{chess.square_name(sq)}"
            self._add(iid, pc, *square_xy(sq))
            self.on_square[sq] = iid
        if spare_queens:  # je eine Reservedame in der Ablage fuer Umwandlungen
            for color in (chess.WHITE, chess.BLACK):
                x, y = self.free_slots[color].pop()
                iid = f"{'w' if color else 'b'}Q_reserve"
                self._add(iid, chess.Piece(chess.QUEEN, color), x, y)
                self.in_grave[iid] = (x, y)

    def _add(self, iid: str, pc: chess.Piece, x: float, y: float):
        self.items[iid] = make_item(iid, pc, x, y)
        self.piece_of[iid] = pc

    def _to_grave(self, iid: str, text: str) -> Action:
        color = self.piece_of[iid].color
        if not self.free_slots[color]:
            raise RuntimeError("Ablage voll")
        slot = self.free_slots[color].pop(0)
        self.in_grave[iid] = slot
        return Action(iid, slot, text)

    def actions_for(self, move: chess.Move) -> list[Action]:
        b = self.board
        san = b.san(move)
        acts: list[Action] = []
        mover = self.on_square[move.from_square]
        if b.is_en_passant(move):
            cap_sq = move.to_square + (-8 if b.turn == chess.WHITE else 8)
        elif b.is_capture(move):
            cap_sq = move.to_square
        else:
            cap_sq = None
        if cap_sq is not None:
            victim = self.on_square.pop(cap_sq)
            acts.append(self._to_grave(victim, f"{san}: {chess.square_name(cap_sq)} abräumen"))
        if b.is_castling(move):
            rook_from, rook_to = _castling_rook(move, b.turn)
            acts.append(Action(mover, square_xy(move.to_square), f"{san}: König"))
            rook = self.on_square.pop(rook_from)
            acts.append(Action(rook, square_xy(rook_to), f"{san}: Turm"))
            self.on_square[rook_to] = rook
        else:
            acts.append(Action(mover, square_xy(move.to_square),
                               f"{san}: {chess.square_name(move.from_square)}-{chess.square_name(move.to_square)}"))
        del self.on_square[move.from_square]
        self.on_square[move.to_square] = mover
        if move.promotion:
            new = chess.Piece(move.promotion, b.turn)
            acts.append(self._to_grave(mover, f"{san}: Bauer in die Ablage"))
            cand = [i for i in self.in_grave if self.piece_of[i] == new and i != mover]
            if not cand:
                raise RuntimeError(f"{san}: keine {new.symbol()} in Ablage/Reserve - bitte von Hand einsetzen")
            iid = sorted(cand, key=lambda i: "reserve" not in i)[0]  # erst geschlagene, dann Reserve
            self.free_slots[new.color].insert(0, self.in_grave.pop(iid))
            acts.append(Action(iid, square_xy(move.to_square), f"{san}: neue Figur einsetzen"))
            self.on_square[move.to_square] = iid
        b.push(move)
        return acts


def _castling_rook(move: chess.Move, color: chess.Color) -> tuple[int, int]:
    rank = 0 if color == chess.WHITE else 7
    if chess.square_file(move.to_square) == 6:
        return chess.square(7, rank), chess.square(5, rank)
    return chess.square(0, rank), chess.square(3, rank)


def plan_game(moves, start: chess.Board | None = None, park_each_move: bool = False,
              progress=None) -> tuple[PickPlacePlanner, ChessTable, list[dict]]:
    """Plant alle Zuege. Liefert Planer (mit Bahn), Tischzustand und eine Zugliste fuer die Anzeige."""
    table = ChessTable(start)
    planner = PickPlacePlanner(table.items)
    plies = []
    for i, mv in enumerate(moves):
        b = table.board
        num = f"{b.fullmove_number}{'.' if b.turn == chess.WHITE else '...'}"
        san = b.san(mv)
        t0 = planner.traj.t[-1] if planner.traj.t else 0.0
        for act in table.actions_for(mv):
            planner.move_item(act.item_id, act.to[0], act.to[1], act.text)
        if park_each_move:
            planner.park()
        plies.append(dict(ply=i + 1, label=f"{num} {san}", t0=t0, t1=planner.traj.t[-1]))
        if progress:
            progress(i + 1, len(moves), san)
    planner.park(label="Ende: Parkposition")
    return planner, table, plies
