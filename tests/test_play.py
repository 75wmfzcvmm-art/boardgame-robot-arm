"""Spielen gegen den Roboter in der Simulation: Referenz, Mensch zieht, Erkennung, Gegenzug."""
import chess
import pytest

pytest.importorskip("cv2")

from remote.camera import SimCamera  # noqa: E402
from remote.robot import CommandError  # noqa: E402
from test_remote_robot import make, run  # noqa: E402


@pytest.fixture
def svc():
    s = make(time_scale=400.0)
    s.camera = SimCamera(s.render_state)
    yield s
    s.close()


def test_full_turn_cycle(svc):
    run(svc, "enable")
    r = svc.submit("play", dict(robot="b", level=2)).result()
    assert r["play"] == dict(robot="b", level=2)
    info = run(svc, "reference")
    assert set(info["views"]) == {"hinten", "vorne"}
    st = svc.snapshot()["vision"]
    assert st["ref"]["current"] and st["view_seq"] >= 1 and svc.view_jpeg[:2] == b"\xff\xd8"

    # Mensch zieht (Simulation: nur im Bild), Roboter erkennt
    svc.submit("sim", dict(human_move="e2e4")).result()
    assert svc.snapshot()["board"]["history"] == []        # Figurenstand unveraendert
    g = run(svc, "detect")
    assert g["move"] == "e2e4" and g["san"] == "e4", g
    assert g["blind"] == []
    assert svc.snapshot()["vision"]["guess"]["move"] == "e2e4"

    # bestaetigen -> Roboter antwortet, scannt neu, parkt
    out = run(svc, "human_move", move=g["move"], reply=True)
    assert out["san"] == "e4"
    rep = out["reply"]
    assert rep["reference"] is True
    b = svc.snapshot()["board"]
    assert b["history"][0] == "e4" and len(b["history"]) == 2 and b["turn"] == "w"
    assert svc.snapshot()["vision"]["ref"]["current"]

    # zweiter Zug: Schlagzug des Menschen wird ebenfalls erkannt, falls moeglich
    board = chess.Board(b["fen"])
    mv = next(m for m in board.legal_moves if not board.is_capture(m) and board.piece_at(m.from_square).piece_type == chess.KNIGHT)
    svc.submit("sim", dict(human_move=mv.uci())).result()
    g2 = run(svc, "detect")
    assert g2["move"] == mv.uci(), g2


def test_detect_needs_current_reference(svc):
    run(svc, "enable")
    with pytest.raises(CommandError, match="Referenz"):
        run(svc, "detect")
    run(svc, "reference")
    run(svc, "move", move="e2e4")            # Roboter zieht ohne neuen Scan: Referenz veraltet
    with pytest.raises(CommandError, match="Referenz"):
        run(svc, "detect")


def test_human_move_without_camera_updates_planner(svc):
    out = run(svc, "human_move", move="e4")
    assert out["san"] == "e4"
    it = svc.planner.items["wP_e2"]
    assert (round(it.x), round(it.y)) == (round(svc.table.items["wP_e2"].x), round(svc.table.items["wP_e2"].y))
    # Roboter kann danach die Figur auf e4 greifen (Planer kennt die neue Lage)
    run(svc, "enable")
    run(svc, "move", move="e5")
    run(svc, "human_move", move="d4")
    r = run(svc, "move", move="exd4")
    assert r["san"] == "exd4"


def test_robot_plays_white_and_game_over(svc):
    run(svc, "enable")
    svc.submit("play", dict(robot="w", level=1)).result()
    r = run(svc, "robot_move")
    assert r["san"] and r["reference"]
    with pytest.raises(CommandError):
        svc.submit("play", dict(robot="x")).result()
    # Schaefermatt-Stellung: Partie vorbei -> kein Gegenzug
    run(svc, "new_game", fen="r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4")
    with pytest.raises(CommandError, match="beendet"):
        run(svc, "robot_move")
