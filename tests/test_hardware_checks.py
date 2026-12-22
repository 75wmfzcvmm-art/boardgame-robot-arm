"""Pruefungen, die vom eingekauften Material abhaengen: 12 V / 5 A fuer die STS3215,
5 V (Mini560) fuer die STS3032, Greifkontrolle ueber den Greiferservo. Alles mit FakeBus."""
import time

import pytest

from arm.config import Calibration
from arm.hardware import Arm, SafetyStop, check_voltage, rail_summary
from arm.servo_bus import FakeBus, Status, error_names
from remote.robot import CommandError, RobotService

from test_remote_robot import make, run


def arm_with(**volts):
    cal = Calibration()
    bus = FakeBus([s.id for s in cal.servos], volts=volts)
    return Arm(bus, cal), bus


def test_voltage_windows_per_model():
    cal = Calibration()
    sts3215 = next(s for s in cal.servos if s.model == "sts3215")
    sts3032 = next(s for s in cal.servos if s.model == "sts3032")
    assert check_voltage(sts3215, 12.0) is None
    assert check_voltage(sts3032, 5.0) is None
    assert "12 V" in check_voltage(sts3032, 12.0)            # Verwechslung am Verteiler
    assert "Netzteil" in check_voltage(sts3215, 5.1)          # nur USB / Netzteil aus
    assert "Mini560" in check_voltage(sts3032, 3.9)


def test_enable_refuses_wrong_wiring():
    arm, bus = arm_with(**{})
    bus.volt[8] = 12.1                                        # Rollservo haengt an 12 V
    with pytest.raises(SafetyStop, match="Servo 8"):
        arm.enable()
    assert not any(bus.torque_on.values()), "Drehmoment darf nicht eingeschaltet sein"
    bus.volt[8] = 5.0
    arm.enable()
    assert all(bus.torque_on.values())


def test_enable_refuses_servo_errors():
    arm, bus = arm_with()
    bus.error[2] = 1 << 5                                     # Ueberlast
    with pytest.raises(SafetyStop, match="Ueberlast"):
        arm.enable()
    assert error_names(1 << 2 | 1 << 3) == ["Temperatur", "Strom"]


def test_rail_current_budget_stops_sustained_overload(monkeypatch):
    arm, bus = arm_with()
    arm.enable()
    q = [0.0, 1.1, -1.6, 0.0, -1.0, 0.0]
    for i in range(1, 7):
        bus.extra_ma[i] = 900.0                               # 6 x ~1 A > 4,5 A Dauer
    arm._monitor(arm_q(arm))                                  # erste Messung: noch kein Stopp
    t0 = time.monotonic()
    monkeypatch.setattr(time, "monotonic", lambda: t0 + 1.0)
    with pytest.raises(SafetyStop, match="12 V-Versorgung"):
        arm._monitor(arm_q(arm))


def arm_q(arm):
    import numpy as np
    from arm.config import JOINTS
    j = arm.read_joints()
    return [float(np.mean(j[n])) for n in JOINTS]


def test_rail_summary_sums_currents():
    cal = Calibration()
    stats = {s.id: Status(2048, 0, 12.0 if s.model == "sts3215" else 5.0, 30, 500.0) for s in cal.servos}
    r = {x["name"]: x for x in rail_summary(cal.servos, stats)}
    assert r["12 V"]["current"] == pytest.approx(3.0) and r["12 V"]["servos"] == 6
    assert r["5 V"]["current"] == pytest.approx(1.5) and r["5 V"]["volt"] == 5.0


def test_grip_check_ok_and_miss_sets_fault():
    s = make()
    try:
        run(s, "enable")
        run(s, "move", move="e2e4")
        g = s.snapshot()["grip"]
        assert g["ok"] and g["piece"].endswith("e2") and g["load"] > 0
        run(s, "sim", miss_grip=True)
        with pytest.raises(CommandError, match="nicht gegriffen"):
            run(s, "move", move="e7e5")
        snap = s.snapshot()
        assert snap["fault"] and "nicht gegriffen" in snap["fault"]["text"]
        # Figur steht noch auf e7: zuruecknehmen und erneut ziehen
        run(s, "grip", width=40)
        while s.snapshot()["pose"]["grip"][2] < 150:
            run(s, "jog", dz=40)
        run(s, "resolve", choice="undo")
        assert s.snapshot()["board"]["history"] == ["e4"]
        run(s, "move", move="e7e5")
        assert s.snapshot()["board"]["history"] == ["e4", "e5"]
    finally:
        s.close()


def test_state_reports_power_and_servo_currents():
    s = make()
    try:
        run(s, "enable")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not s.snapshot()["power"]:
            time.sleep(0.05)
        snap = s.snapshot()
        names = {r["name"] for r in snap["power"]}
        assert names == {"12 V", "5 V"}
        sv = {x["id"]: x for x in snap["servos"]}
        assert sv[7]["model"] == "sts3032" and sv[7]["volt"] == 5.0 and sv[1]["amps"] is not None
        with pytest.raises(CommandError, match="Simulation"):
            RobotService._immediate(type("X", (), {"sim": False})(), "sim", {})
    finally:
        s.close()
