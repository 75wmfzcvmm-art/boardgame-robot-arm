"""Inbetriebnahme und Kalibrierung am echten Arm.

    python -m arm.calibrate scan                 Servos am Bus suchen
    python -m arm.calibrate set-id 1 7           ID aendern (nur EIN Servo am Bus!)
    python -m arm.calibrate direction            Drehrichtung jedes Servos bestimmen
    python -m arm.calibrate zero                 Nullpunkt in der Kalibrierpose speichern
    python -m arm.calibrate show                 Gelenkwinkel und Greifpunkt live anzeigen
    python -m arm.calibrate board                Brettlage einlernen (a1 und h8 antippen)

Kalibrierpose (alle Winkel wie in kinematics.py):
    Basis 0 (Arm zeigt Richtung Brettmitte), Oberarm senkrecht (Schulter 90 Grad),
    Unterarm waagrecht nach vorne (Ellbogen -90 Grad), Greifer senkrecht nach unten
    (Nicken -90 Grad), Finger schliessen quer zum Arm (Rollen 0), Greifer ganz zu.
Am einfachsten mit einer gedruckten Lehre (Winkel 90 Grad) am Ober- und Unterarm.
"""
from __future__ import annotations

import argparse
import json
import math
import time

from .config import CALIB_FILE, GEOM, JOINT_LIMITS_DEG, JOINTS, Calibration
from .hardware import TICKS_PER_DEG, ticks_to_joint
from .kinematics import forward

CAL_POSE_DEG = {"base": 0.0, "shoulder": 90.0, "elbow": -90.0, "forearm_roll": 0.0,
                "wrist_pitch": -90.0, "wrist_roll": 0.0}


def _bus(cal: Calibration, port: str | None):
    from .servo_bus import ServoBus
    return ServoBus(port or cal.port, cal.baudrate)


def cmd_scan(cal, args):
    bus = _bus(cal, args.port)
    found = [i for i in range(1, 21) if bus.ping(i)]
    print("gefunden:", found or "keine")
    for i in found:
        st = bus.status(i)
        print(f"  Servo {i}: Position {st.position}, {st.voltage:.1f} V, {st.temperature} Grad C")
    want = {s.id for s in cal.servos}
    if set(found) != want:
        print("erwartet:", sorted(want), "- fehlende IDs mit set-id vergeben (immer nur ein Servo am Bus)")


def cmd_set_id(cal, args):
    bus = _bus(cal, args.port)
    if not bus.ping(args.old):
        raise SystemExit(f"Servo {args.old} antwortet nicht")
    bus.set_id(args.old, args.new)
    print("ok" if bus.ping(args.new) else "neue ID antwortet nicht - Stromversorgung pruefen")


def cmd_direction(cal, args):
    """Jeden Servo einzeln ein Stueck bewegen; der Nutzer sagt, ob das Gelenk positiv drehte."""
    bus = _bus(cal, args.port)
    bus.torque([s.id for s in cal.servos], False)
    hints = {
        "base": "Arm schwenkt nach LINKS (von hinten gesehen, zur a-Linie, +Y)",
        "shoulder": "Oberarm hebt sich (nach oben/hinten)",
        "elbow": "Unterarm hebt sich (Ellbogen streckt sich nach oben)",
        "forearm_roll": "Unterarm dreht im Uhrzeigersinn, von hinten gesehen",
        "wrist_pitch": "Greifer nickt nach oben",
        "wrist_roll": "Greifer dreht im Uhrzeigersinn, von oben gesehen",
        "gripper": "Finger gehen AUF",
    }
    for s in cal.servos:
        partner = [p for p in cal.servos if p.joint == s.joint and p.id != s.id]
        input(f"\nServo {s.id} ({s.joint}). Arm abstuetzen, Enter = bewegen")
        start = bus.position(s.id)
        bus.write(s.id, "TORQUE_ENABLE", 1)
        step = int(10 * TICKS_PER_DEG * (s.ratio if s.joint != "gripper" else 1))
        bus.sync_goal({s.id: (start + step, 300)})
        time.sleep(1.0)
        ans = input(f"  Positive Richtung = {hints[s.joint]}. Ist das passiert? [j/n] ").strip().lower()
        s.dir = 1 if ans.startswith("j") else -1
        bus.sync_goal({s.id: (start, 300)})
        time.sleep(1.0)
        bus.write(s.id, "TORQUE_ENABLE", 0)
        if s.joint == "gripper":
            cal.gripper_dir = s.dir
        if partner:
            print(f"  (Partner {[p.id for p in partner]} war drehmomentfrei und lief ueber den Riemen mit)")
    cal.save()
    print(f"\nRichtungen gespeichert in {CALIB_FILE}")


def cmd_zero(cal, args):
    bus = _bus(cal, args.port)
    bus.torque([s.id for s in cal.servos], False)
    input("Arm in die Kalibrierpose bringen (siehe Hilfe oben), Greifer ganz schliessen, dann Enter")
    for s in cal.servos:
        ticks = bus.position(s.id)
        if s.joint == "gripper":
            cal.gripper_closed_ticks = ticks
            continue
        ang = CAL_POSE_DEG[s.joint]
        s.offset = int(round(ticks - s.center - s.dir * s.ratio * ang * TICKS_PER_DEG))
        lo, hi = JOINT_LIMITS_DEG[s.joint]
        t_lo, t_hi = sorted(s.center + s.offset + s.dir * s.ratio * a * TICKS_PER_DEG for a in (lo, hi))
        ok = s.min_ticks <= t_lo and t_hi <= s.max_ticks
        print(f"Servo {s.id} {s.joint:13s} Ist {ticks:5d}  Offset {s.offset:+5d}  "
              f"Bereich {t_lo:6.0f}..{t_hi:6.0f} {'ok' if ok else '<- AUSSERHALB 0..4095'}")
        if not ok:
            print("   -> Horn/Riemenscheibe um einen Zahn versetzen oder Gelenkgrenze enger setzen")
    cal.save()
    print(f"gespeichert: {CALIB_FILE}")


def cmd_show(cal, args):
    bus = _bus(cal, args.port)
    bus.torque([s.id for s in cal.servos], False)
    print("Arm von Hand bewegen, Strg+C beendet")
    try:
        while True:
            q = []
            for j in JOINTS:
                specs = [s for s in cal.servos if s.joint == j]
                vals = [ticks_to_joint(s, bus.position(s.id)) for s in specs]
                q.append(sum(vals) / len(vals) if vals else 0.0)
            f = forward(q)
            print("  ".join(f"{j[:5]} {math.degrees(a):7.1f}" for j, a in zip(JOINTS, q)),
                  f"| Greifpunkt {f.grip.round(1)}", end="\r")
            time.sleep(0.2)
    except KeyboardInterrupt:
        print()


def cmd_board(cal, args):
    """Greifpunkt von Hand auf die Mitte von a1 und h8 fuehren (Finger zu, Spitze aufs Brett)."""
    from games.chess.board import BOARD_CALIB_FILE
    bus = _bus(cal, args.port)
    bus.torque([s.id for s in cal.servos], False)
    pts = {}
    for sq in ("a1", "h8"):
        input(f"Greifpunkt ueber die Mitte von {sq} (Fingerspitzen auf dem Brett), Enter")
        q = []
        for j in JOINTS:
            specs = [s for s in cal.servos if s.joint == j]
            vals = [ticks_to_joint(s, bus.position(s.id)) for s in specs]
            q.append(sum(vals) / len(vals) if vals else 0.0)
        f = forward(q)
        tip_z = f.grip[2] - GEOM.finger_below_grip
        pts[sq] = [float(f.grip[0]), float(f.grip[1]), float(tip_z)]
        print(f"  {sq}: {pts[sq]}")
    BOARD_CALIB_FILE.parent.mkdir(parents=True, exist_ok=True)
    BOARD_CALIB_FILE.write_text(json.dumps(pts, indent=2))
    print(f"gespeichert: {BOARD_CALIB_FILE}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", help="z. B. COM3 oder /dev/ttyUSB0 (Standard aus der Kalibrierdatei)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", parents=[common])
    p = sub.add_parser("set-id", parents=[common])
    p.add_argument("old", type=int)
    p.add_argument("new", type=int)
    for c in ("direction", "zero", "show", "board"):
        sub.add_parser(c, parents=[common])
    args = ap.parse_args(argv)
    cal = Calibration.load()
    {"scan": cmd_scan, "set-id": cmd_set_id, "direction": cmd_direction, "zero": cmd_zero,
     "show": cmd_show, "board": cmd_board}[args.cmd](cal, args)


if __name__ == "__main__":
    main()
