import chess
import numpy as np
import pytest

from arm.config import JOINT_VMAX_DEG_S, JOINTS
from arm.kinematics import forward
from games.chess.board import graveyard_slots, square_xy
from games.chess.move_planner import ChessTable, plan_game


def acts(fen, uci):
    tab = ChessTable(chess.Board(fen))
    return tab, tab.actions_for(chess.Move.from_uci(uci))


def test_board_orientation():
    a1, h1, a8 = square_xy(chess.A1), square_xy(chess.H1), square_xy(chess.A8)
    assert a1[1] > 0 > h1[1]           # a-Linie links (+Y) vom Arm aus gesehen
    assert a8[0] > a1[0]               # Reihe 8 weiter weg


def test_capture_removes_victim_first():
    tab, a = acts("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5")
    assert [x.item_id for x in a] == ["bP_d5", "wP_e4"]
    assert a[0].to in graveyard_slots(chess.BLACK)


def test_en_passant_clears_other_square():
    tab, a = acts("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", "e5d6")
    assert a[0].item_id == "bP_d5"     # Bauer steht auf d5, nicht auf dem Zielfeld d6
    assert a[1].to == square_xy(chess.D6)


@pytest.mark.parametrize("uci,rook,rto", [("e1g1", "wR_h1", chess.F1), ("e1c1", "wR_a1", chess.D1)])
def test_castling_king_then_rook(uci, rook, rto):
    tab, a = acts("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", uci)
    assert [x.item_id for x in a] == ["wK_e1", rook]
    assert a[1].to == square_xy(rto)


def test_promotion_uses_reserve_queen():
    tab, a = acts("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q")
    assert [x.item_id for x in a] == ["wP_a7", "wP_a7", "wQ_reserve"]
    assert a[0].to == square_xy(chess.A8) and a[2].to == square_xy(chess.A8)
    assert tab.on_square[chess.A8] == "wQ_reserve"


def test_graveyard_has_room():
    for c in (chess.WHITE, chess.BLACK):
        assert len(graveyard_slots(c)) >= 16   # 15 Figuren + Reservedame


@pytest.mark.slow
def test_special_moves_plan_collision_free():
    """Kurze Partie mit Rochade, Schlagen, en passant und Umwandlung komplett planen."""
    b = chess.Board()
    sans = "e4 d5 exd5 c6 dxc6 Nf6 cxb7 e5 bxa8=Q Bc5 Nf3 O-O".split()
    moves = []
    for s in sans:
        m = b.parse_san(s)
        moves.append(m)
        b.push(m)
    planner, table, plies = plan_game(moves)
    tr = planner.traj
    t, q, grip = tr.as_arrays()
    # 1) keine Kollision: jedes Stueck wurde mit seinem Mindestabstand geprueft
    assert all(d >= 0.5 for _, d, _ in tr.min_clear)
    # 2) stetige Bahn, Gelenkgeschwindigkeiten eingehalten
    dq = np.abs(np.diff(q, axis=0)) / np.diff(t)[:, None]
    vmax = np.radians([JOINT_VMAX_DEG_S[j] for j in JOINTS])
    assert (dq <= vmax * 1.01).all()
    # 3) Endstellung: jede Figur steht auf dem Feld, auf dem sie laut Brett stehen muss
    for sq, iid in table.on_square.items():
        it = planner.items[iid]
        assert np.allclose((it.x, it.y), square_xy(sq))
    assert set(table.on_square) == set(table.board.piece_map())
    # 4) zu jedem Greifen gehoert eine Greifkontrolle und ein Loslassen, am Ende haengt nichts mehr
    kinds = [e[1] for e in sorted(tr.events, key=lambda e: e[0])]
    assert kinds == ["attach", "check_grip", "detach"] * (len(kinds) // 3)
    assert planner.held is None
    assert forward(q[-1]).grip[2] > 0
