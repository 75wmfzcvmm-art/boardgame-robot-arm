import math

import numpy as np

from arm.config import BOARD
from arm.hardware import Arm
from arm.servo_bus import FakeBus
from arm.trajectory import DT, Segment, min_jerk, solve_segment


def test_min_jerk_boundary():
    tau = np.array([0.0, 1.0])
    assert np.allclose(min_jerk(tau), [0, 1])
    h = 1e-6
    for t0 in (0.0, 1.0 - 2 * h):
        v = (min_jerk(np.array([t0 + h])) - min_jerk(np.array([t0])))[0] / h
        assert abs(v) < 1e-4    # Geschwindigkeit 0 an den Enden


def test_segment_is_smooth_and_continuous():
    seg = Segment(np.array([200.0, 150.0, BOARD.z + 150]), np.array([480.0, -170.0, BOARD.z + 150]),
                  0.0, math.radians(60), 15.0, 15.0, "test")
    t, q, _ = solve_segment(seg)
    dq = np.diff(q, axis=0) / DT
    ddq = np.diff(dq, axis=0) / DT
    assert np.abs(dq[0]).max() < 0.05 and np.abs(dq[-1]).max() < 0.05   # Start und Ende in Ruhe
    assert np.abs(ddq).max() < 15.0                                    # keine Spruenge


def test_play_on_fake_bus():
    seg = Segment(np.array([250.0, 0.0, BOARD.z + 120]), np.array([300.0, 50.0, BOARD.z + 100]),
                  0.0, 0.0, 10.0, 10.0, "test")
    t, q, g = solve_segment(seg)
    bus = FakeBus(range(1, 10))
    arm = Arm(bus)
    arm.goals_for(q[0], 10.0)
    arm.lim.check_every = 10 ** 9   # FakeBus liefert keine echten Lastwerte
    arm.play(t * 0, q, g)           # Zeit 0: nicht warten
    assert bus.sent == len(t)
    # Doppelantriebe stehen auf demselben Gelenkwinkel
    j = arm.read_joints()
    assert abs(j["shoulder"][0] - j["shoulder"][1]) < 1e-3
    assert abs(j["elbow"][0] - j["elbow"][1]) < 1e-3
