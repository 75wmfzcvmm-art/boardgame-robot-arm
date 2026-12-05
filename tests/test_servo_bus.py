import math

from arm.config import ServoSpec
from arm.hardware import joint_to_ticks, ticks_to_joint
from arm.servo_bus import (BROADCAST, PING, REG, SYNC_WRITE, checksum, decode_signed, encode_signed,
                           packet, sync_write_packet, u16)


def test_ping_packet():
    # Beispiel aus dem Feetech-Handbuch: PING an ID 1 -> FF FF 01 02 01 FB
    assert packet(1, PING) == bytes.fromhex("FFFF010201FB")


def test_write_goal_position_packet():
    # Position 2048 an ID 1: FF FF 01 05 03 2A 00 08 CHK
    pkt = packet(1, 0x03, bytes([REG["GOAL_POSITION"][0]]) + u16(2048))
    assert pkt[:8] == bytes.fromhex("FFFF0105032A0008")
    assert pkt[-1] == checksum(pkt[2:-1])
    assert (sum(pkt[2:]) & 0xFF) == 0xFF   # Summe inkl. Pruefsumme = 0xFF


def test_sync_write_layout():
    pkt = sync_write_packet(42, {1: u16(100) + u16(0) + u16(500), 2: u16(200) + u16(0) + u16(500)})
    assert pkt[2] == BROADCAST and pkt[4] == SYNC_WRITE
    assert pkt[3] == (6 + 1) * 2 + 4     # LEN = (L+1)*N + 4
    assert pkt[5:7] == bytes([42, 6])
    assert pkt[7] == 1 and pkt[14] == 2


def test_signed_encoding():
    for v in (0, 1, 2047, -1, -300):
        assert decode_signed(encode_signed(v)) == v
    assert encode_signed(-1) == 0x8001


def test_joint_ticks_roundtrip_with_ratio():
    s = ServoSpec(2, "shoulder", "sts3215", ratio=3.0, dir=-1, offset=2000)
    for deg in (20, 64, 105):
        t = joint_to_ticks(s, math.radians(deg))
        assert abs(math.degrees(ticks_to_joint(s, t)) - deg) < 0.1
    # 1 Grad am Gelenk = 3 Grad am Servo = 34 Ticks
    d = joint_to_ticks(s, math.radians(61)) - joint_to_ticks(s, math.radians(60))
    assert abs(abs(d) - 34) <= 1
