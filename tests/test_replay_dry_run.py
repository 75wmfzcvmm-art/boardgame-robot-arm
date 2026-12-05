"""Trockenlauf von ``games.chess.replay`` mit FakeBus: kein serieller Port, keine Kalibrierdatei."""
import builtins
import math
import time

import numpy as np
import pytest

import arm.servo_bus
from arm.config import CALIB_FILE, JOINT_LIMITS_DEG, JOINTS
from arm.trajectory import DT
from games.chess import replay


def _fake_plan(n_plies=5, ply_s=1.0):
    """Kleiner synthetischer Plan: Gelenke pendeln um die Mitte ihres Bereichs."""
    n = int(round(n_plies * ply_s / DT)) + 1
    t = np.arange(n) * DT
    mid = np.radians([sum(JOINT_LIMITS_DEG[j]) / 2 for j in JOINTS])
    q = mid[None, :] + 0.2 * np.sin(t)[:, None]
    grip = np.full(n, 10.0)
    plies = [dict(label=f"Halbzug {k + 1}", t1=(k + 1) * ply_s - DT) for k in range(n_plies)]
    return dict(t=t, q=q, grip=grip, plies=plies)


@pytest.fixture
def no_real_bus(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("Trockenlauf darf keinen echten ServoBus oeffnen")
    monkeypatch.setattr(arm.servo_bus, "ServoBus", boom)


def test_dry_run_uses_fakebus_and_stops_after_n_plies(monkeypatch, no_real_bus):
    calib_existed = CALIB_FILE.exists()
    prompts = []
    monkeypatch.setattr(builtins, "input", lambda msg="": prompts.append(msg) or "")
    p = _fake_plan(n_plies=5, ply_s=1.0)

    t0 = time.perf_counter()
    res = replay.run_on_arm(p, None, step=True, speed=20.0, dry_run=True, max_plies=3)
    elapsed = time.perf_counter() - t0

    # genau 3 Halbzuege, je eine Enter-Abfrage, keine Netzteil-/Drehmoment-Frage
    assert res["plies"] == 3
    assert len(prompts) == 3 and all("Halbzug" in m for m in prompts)
    assert not any("Drehmoment" in m or "Netzteil" in m for m in prompts)
    # FakeBus hat Ziele bekommen, Drehmoment ist am Ende wieder aus
    assert res["packets"] > 0
    assert not any(res["bus"].torque_on.values())
    # Wartezeiten skaliert: 3 s Bahn + 4 s Anfahrt bei Tempo 20 statt ~7 s
    assert elapsed < 2.0
    # Kalibrierdatei wird weder verlangt noch angelegt
    assert CALIB_FILE.exists() == calib_existed


def test_dry_run_plays_whole_game_with_tail(monkeypatch, no_real_bus):
    monkeypatch.setattr(builtins, "input", lambda msg="": "")
    p = _fake_plan(n_plies=2, ply_s=0.5)
    res = replay.run_on_arm(p, None, step=False, speed=50.0, dry_run=True)
    assert res["plies"] == 2
    # letzte Zielposition = letzter Punkt der Bahn (Endstueck nach dem letzten Halbzug gefahren)
    from arm.hardware import Arm
    a = Arm(res["bus"])
    expect = a.goals_for(p["q"][-1], p["grip"][-1])
    assert all(res["bus"].pos[i] == v for i, v in expect.items())


def test_cli_dry_run_wiring(monkeypatch, no_real_bus):
    monkeypatch.setattr(replay, "plan", lambda pgn, use_cache=True: _fake_plan(n_plies=4, ply_s=0.4))
    monkeypatch.setattr(replay, "report", lambda p: None)
    seen = {}
    real = replay.run_on_arm

    def spy(p, port, step, speed, dry_run=False, max_plies=None):
        seen.update(step=step, speed=speed, dry_run=dry_run, max_plies=max_plies)
        return real(p, port, step, speed, dry_run=dry_run, max_plies=max_plies)

    monkeypatch.setattr(replay, "run_on_arm", spy)
    monkeypatch.setattr(builtins, "input", lambda msg="": "")
    replay.main(["dummy.pgn", "--dry-run", "--step", "--speed", "20", "--plies", "3"])
    assert seen == dict(step=True, speed=20.0, dry_run=True, max_plies=3)


def test_cli_run_and_dry_run_exclusive(capsys):
    with pytest.raises(SystemExit):
        replay.main(["dummy.pgn", "--run", "--dry-run"])
