"""Robot-Service der Fernsteuerung, komplett in der Simulation (FakeBus, Zeitraffer)."""
import math
import time

import chess
import pytest

from arm.config import Calibration
from arm.servo_bus import FakeBus
from games.chess.board import square_xy
from remote.robot import CommandError, RobotService

START = chess.Board().fen()


def make(time_scale=200.0, games_dir=None):
    cal = Calibration()          # Standardwerte, unabhaengig von einer vorhandenen Kalibrierdatei
    kw = dict(games_dir=games_dir) if games_dir else {}
    events = []
    svc = RobotService(FakeBus([s.id for s in cal.servos]), cal, sim=True, time_scale=time_scale,
                       on_event=lambda lvl, txt: events.append((lvl, txt)), **kw)
    svc.events = events
    return svc.start()


@pytest.fixture
def svc():
    s = make()
    yield s
    s.close()


def run(svc, name, **args):
    return svc.submit(name, args).result(timeout=120)


def wait_for(pred, timeout=30.0):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.01)
    raise AssertionError("Bedingung nicht erreicht")


def moving(svc, min_progress=0.15):
    j = svc.snapshot()["job"]
    return bool(j) and j["step"] != "plane ..." and j["progress"] > min_progress


def test_motion_needs_torque(svc):
    with pytest.raises(CommandError, match="Drehmoment"):
        run(svc, "hover", square="e4")
    assert run(svc, "enable") == dict(torque=True)
    assert svc.snapshot()["torque"]


def test_hover_and_move_update_pose_and_board(svc):
    run(svc, "enable")
    run(svc, "hover", square="e4")
    x, y = square_xy(chess.E4)
    gx, gy, _ = svc.snapshot()["pose"]["grip"]
    assert math.hypot(gx - x, gy - y) < 1.0
    res = run(svc, "move", move="e2e4")
    assert res["san"] == "e4"
    st = svc.snapshot()
    assert st["board"]["history"] == ["e4"] and st["board"]["turn"] == "b"
    assert "e7e5" in st["board"]["legal"]
    # simulierte Kamera sieht den Bauern auf e4
    _, _, items = svc.render_state()
    pawn = next(i for i in items if i["id"] == "wP_e2")
    assert math.hypot(pawn["x"] - x, pawn["y"] - y) < 1.0
    run(svc, "move", move="Nf6")           # SAN geht auch
    assert svc.snapshot()["board"]["history"] == ["e4", "Nf6"]


def test_illegal_move_changes_nothing(svc):
    run(svc, "enable")
    with pytest.raises(CommandError, match="nicht erlaubt"):
        run(svc, "move", move="e2e5")
    with pytest.raises(CommandError, match="nicht lesbar"):
        run(svc, "move", move="hallo")
    assert svc.snapshot()["board"]["fen"] == START


def test_busy_rejects_second_command():
    s = make(time_scale=5.0)
    try:
        run(s, "enable")
        fut = s.submit("move", dict(move="e2e4"))
        with pytest.raises(CommandError, match="beschaeftigt"):
            s.submit("park").result(1)
        fut.result(120)
    finally:
        s.close()


def test_stop_mid_move_sets_fault_and_undo_restores():
    s = make(time_scale=4.0)
    try:
        run(s, "enable")
        fut = s.submit("move", dict(move="g1f3"))
        wait_for(lambda: moving(s, 0.3))
        assert s.submit("stop").result(1) == {}
        with pytest.raises(CommandError, match="angehalten"):
            fut.result(30)
        st = s.snapshot()
        assert st["fault"]["kind"] == "move" and st["fault"]["move"] == "Nf3"
        # Im Stoerfall: keine normalen Fahrten, aber hoch und Greifer auf
        with pytest.raises(CommandError, match="Stoerfall"):
            run(s, "hover", square="e4")
        with pytest.raises(CommandError, match="senkrecht"):
            run(s, "jog", dx=5)
        z0 = s.snapshot()["pose"]["grip"][2]
        run(s, "grip", width=40)
        if z0 < 120:                        # Finger noch zwischen den Figuren: schliessen verboten
            with pytest.raises(CommandError, match="freifahren"):
                run(s, "resolve", choice="undo")
        while s.snapshot()["pose"]["grip"][2] < 150:
            run(s, "jog", dz=40)            # im Stoerfall ungeprueft, nur senkrecht
        assert s.snapshot()["pose"]["grip"][2] >= z0 + 40 or z0 >= 150
        run(s, "resolve", choice="undo")
        st = s.snapshot()
        assert st["fault"] is None and st["board"]["fen"] == START
        run(s, "park")                     # danach wieder normal fahrbar
    finally:
        s.close()


def test_resolve_done_keeps_move():
    s = make(time_scale=4.0)
    try:
        run(s, "enable")
        fut = s.submit("move", dict(move="e2e4"))
        wait_for(lambda: moving(s, 0.5))
        s.stop("Test")
        with pytest.raises(CommandError):
            fut.result(30)
        run(s, "grip", width=40)
        while s.snapshot()["pose"]["grip"][2] < 150:
            run(s, "jog", dz=40)
        run(s, "resolve", choice="done")
        assert s.snapshot()["board"]["history"] == ["e4"]
    finally:
        s.close()


def test_watchdog_stops_when_controller_lost():
    s = make(time_scale=4.0)
    alive = {"v": True}
    s.controller_alive = lambda: alive["v"]
    try:
        run(s, "enable")
        fut = s.submit("scan")
        wait_for(lambda: moving(s, 0.1))
        alive["v"] = False
        with pytest.raises(CommandError, match="Verbindung"):
            fut.result(30)
        assert s.snapshot()["fault"] is None        # keine Figur betroffen
        # ohne Verbindung startet nichts, der Figurenstand bleibt
        with pytest.raises(CommandError, match="nicht gestartet"):
            run(s, "move", move="e2e4")
        assert s.snapshot()["board"]["fen"] == START
    finally:
        s.close()


def test_jog_limits(svc):
    run(svc, "enable")
    with pytest.raises(CommandError, match="zu gross"):
        run(svc, "jog", dz=-80)
    run(svc, "hover", square="d4")         # leeres Feld, Finger 15 mm ueber dem Brett
    with pytest.raises(CommandError, match="Brett"):
        run(svc, "jog", dz=-20)
    run(svc, "jog", dx=10, dy=-10, drot=15)
    with pytest.raises(CommandError, match="ungueltig"):
        run(svc, "jog", dx=float("nan"))


def test_speed_is_clamped(svc):
    assert svc.submit("speed", dict(value=5)).result(1) == dict(speed=1.0)
    assert svc.submit("speed", dict(value=0)).result(1) == dict(speed=0.1)


def test_replay_step_mode(tmp_path):
    (tmp_path / "kurz.pgn").write_text('[White "A"]\n[Black "B"]\n\n1. e4 e5 2. Nf3 *\n', encoding="utf-8")
    s = make(games_dir=tmp_path)
    try:
        assert s.games[0]["plies"] == 3
        run(s, "enable")
        with pytest.raises(CommandError, match="nicht gefunden"):
            run(s, "replay", game="../pyproject.toml")
        fut = s.submit("replay", dict(game="kurz.pgn", step=True))
        wait_for(lambda: (s.snapshot()["replay"] or {}).get("waiting"))
        assert s.snapshot()["replay"]["next"] == "1. e4"
        with pytest.raises(CommandError, match="beschaeftigt"):
            s.submit("move", dict(move="d2d4")).result(1)
        s.submit("replay_next").result(1)
        wait_for(lambda: (s.snapshot()["replay"] or {}).get("ply") == 1
                 and s.snapshot()["replay"]["waiting"])
        s.submit("replay_pause", dict(on=False)).result(1)      # Rest am Stueck
        assert fut.result(120) == dict(ply=3)
        assert s.snapshot()["board"]["history"] == ["e4", "e5", "Nf3"]
        assert s.snapshot()["replay"] is None
        with pytest.raises(CommandError, match="Anfangsstellung"):
            run(s, "replay", game="kurz.pgn")
        run(s, "new_game")
        assert s.snapshot()["board"]["fen"] == START
    finally:
        s.close()


def test_replay_stop_while_waiting(tmp_path):
    (tmp_path / "k.pgn").write_text("1. d4 d5 *\n", encoding="utf-8")
    s = make(games_dir=tmp_path)
    try:
        run(s, "enable")
        fut = s.submit("replay", dict(game="k.pgn", step=True))
        wait_for(lambda: (s.snapshot()["replay"] or {}).get("waiting"))
        s.stop()
        assert fut.result(30) == dict(ply=0)
        assert s.snapshot()["fault"] is None and not s.snapshot()["busy"]
    finally:
        s.close()
