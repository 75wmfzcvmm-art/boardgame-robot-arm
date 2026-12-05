"""Feetech-STS-Busprotokoll (STS3215, STS3032) ueber den Waveshare Bus Servo Adapter (A).

Paket:  FF FF  ID  LEN  INSTR  PARAM...  CHK      LEN = Anzahl PARAM + 2
        CHK = ~(ID + LEN + INSTR + sum(PARAM)) & 0xFF
STS-Servos speichern 16-Bit-Werte Little-Endian, negative Werte mit Vorzeichenbit 15.

Registeradressen (STS-Serie, gegengeprueft mit der Feetech-Tabelle in LeRobot):
"""
from __future__ import annotations

import time
from dataclasses import dataclass

# --- Instruktionen
PING, READ, WRITE, REG_WRITE, ACTION, SYNC_READ, SYNC_WRITE = 0x01, 0x02, 0x03, 0x04, 0x05, 0x82, 0x83
BROADCAST = 0xFE

# --- Register (Adresse, Laenge)
REG = {
    "ID": (5, 1),
    "BAUD_RATE": (6, 1),
    "MIN_ANGLE": (9, 2),
    "MAX_ANGLE": (11, 2),
    "OFFSET": (31, 2),          # Homing-Offset, Vorzeichenbit 11
    "MODE": (33, 1),            # 0 = Position
    "TORQUE_ENABLE": (40, 1),
    "ACCELERATION": (41, 1),    # Einheit 100 Schritte/s^2
    "GOAL_POSITION": (42, 2),
    "GOAL_TIME": (44, 2),
    "GOAL_SPEED": (46, 2),      # Schritte/s
    "LOCK": (55, 1),            # 0 = EEPROM beschreibbar
    "PRESENT_POSITION": (56, 2),
    "PRESENT_SPEED": (58, 2),
    "PRESENT_LOAD": (60, 2),    # 0,1 % , Vorzeichenbit 10
    "PRESENT_VOLTAGE": (62, 1),  # 0,1 V
    "PRESENT_TEMPERATURE": (63, 1),  # Grad C
    "MOVING": (66, 1),
    "PRESENT_CURRENT": (69, 2),  # 6,5 mA
}


def checksum(body: bytes) -> int:
    return (~sum(body)) & 0xFF


def packet(servo_id: int, instr: int, params: bytes = b"") -> bytes:
    body = bytes([servo_id, len(params) + 2, instr]) + params
    return b"\xff\xff" + body + bytes([checksum(body)])


def encode_signed(v: int, sign_bit: int = 15) -> int:
    return (-v | (1 << sign_bit)) if v < 0 else v


def decode_signed(v: int, sign_bit: int = 15) -> int:
    return -(v & ~(1 << sign_bit)) if v & (1 << sign_bit) else v


def u16(v: int) -> bytes:
    return bytes([v & 0xFF, (v >> 8) & 0xFF])


def sync_write_packet(address: int, data: dict[int, bytes]) -> bytes:
    """Ein Paket fuer alle Servos: jeder bekommt seine Bytes ab ``address``."""
    lens = {len(d) for d in data.values()}
    if len(lens) != 1:
        raise ValueError("alle Datenbloecke muessen gleich lang sein")
    n = lens.pop()
    params = bytes([address, n]) + b"".join(bytes([i]) + d for i, d in sorted(data.items()))
    return packet(BROADCAST, SYNC_WRITE, params)


class BusError(IOError):
    pass


@dataclass
class Status:
    position: int
    load: int
    voltage: float
    temperature: int


class ServoBus:
    """Duenne Schicht ueber pyserial. Der Waveshare-Adapter schaltet die Halbduplex-Richtung
    selbst um; falls ein Adapter das gesendete Paket zuruecklesen laesst (Echo), ``echo=True``."""

    def __init__(self, port: str, baudrate: int = 1_000_000, timeout: float = 0.02, echo: bool = False):
        import serial  # erst hier, damit Simulation/Tests ohne pyserial laufen
        self.ser = serial.Serial(port, baudrate, timeout=timeout)
        self.echo = echo

    def close(self):
        self.ser.close()

    # ---------------------------------------------------------------- Low level
    def _tx(self, pkt: bytes):
        self.ser.reset_input_buffer()
        self.ser.write(pkt)
        self.ser.flush()
        if self.echo:
            self.ser.read(len(pkt))

    def _rx(self, servo_id: int) -> bytes:
        hdr = self.ser.read(4)
        while len(hdr) == 4 and hdr[:2] != b"\xff\xff":   # bis zum Paketanfang vorspulen
            nxt = self.ser.read(1)
            if not nxt:
                break
            hdr = hdr[1:] + nxt
        if len(hdr) < 4 or hdr[:2] != b"\xff\xff":
            raise BusError(f"Servo {servo_id}: keine Antwort")
        sid, ln = hdr[2], hdr[3]
        rest = self.ser.read(ln)
        if len(rest) != ln:
            raise BusError(f"Servo {servo_id}: Antwort unvollstaendig")
        err, params, chk = rest[0], rest[1:-1], rest[-1]
        if checksum(bytes([sid, ln, err]) + params) != chk:
            raise BusError(f"Servo {servo_id}: Pruefsumme falsch")
        if sid != servo_id:
            raise BusError(f"Antwort von Servo {sid} statt {servo_id}")
        if err:
            raise BusError(f"Servo {servo_id}: Fehlerbits 0x{err:02X} "
                           f"(Spannung/Winkel/Ueberhitzung/Strom/Ueberlast)")
        return params

    # ---------------------------------------------------------------- Befehle
    def ping(self, servo_id: int) -> bool:
        try:
            self._tx(packet(servo_id, PING))
            self._rx(servo_id)
            return True
        except BusError:
            return False

    def read(self, servo_id: int, reg: str) -> int:
        addr, n = REG[reg]
        self._tx(packet(servo_id, READ, bytes([addr, n])))
        p = self._rx(servo_id)
        return p[0] if n == 1 else p[0] | (p[1] << 8)

    def write(self, servo_id: int, reg: str, value: int):
        addr, n = REG[reg]
        data = bytes([value & 0xFF]) if n == 1 else u16(value)
        self._tx(packet(servo_id, WRITE, bytes([addr]) + data))
        if servo_id != BROADCAST:
            self._rx(servo_id)

    def torque(self, ids, on: bool):
        for i in ids:
            self.write(i, "TORQUE_ENABLE", 1 if on else 0)

    def sync_goal(self, goals: dict[int, tuple[int, int]]):
        """Zielposition + Geschwindigkeit fuer mehrere Servos in einem Paket (keine Antwort).
        goals: id -> (Position in Ticks, Geschwindigkeit in Schritten/s)."""
        data = {i: u16(encode_signed(pos)) + u16(0) + u16(max(0, min(spd, 3400)))
                for i, (pos, spd) in goals.items()}
        self._tx(sync_write_packet(REG["GOAL_POSITION"][0], data))

    def position(self, servo_id: int) -> int:
        return decode_signed(self.read(servo_id, "PRESENT_POSITION"))

    def status(self, servo_id: int) -> Status:
        addr = REG["PRESENT_POSITION"][0]
        self._tx(packet(servo_id, READ, bytes([addr, 8])))     # 56..63 in einem Rutsch
        p = self._rx(servo_id)
        pos = decode_signed(p[0] | p[1] << 8)
        load = decode_signed(p[4] | p[5] << 8, 10)
        return Status(pos, load, p[6] / 10.0, p[7])

    def set_id(self, old: int, new: int):
        self.write(old, "LOCK", 0)
        self.write(old, "ID", new)
        time.sleep(0.05)
        self.write(new, "LOCK", 1)


class FakeBus:
    """Ersatz-Bus fuer Trockenlaeufe: merkt sich Zielpositionen, Servos 'fahren' sofort hin."""

    def __init__(self, ids):
        self.pos = {i: 2048 for i in ids}
        self.torque_on = {i: False for i in ids}
        self.sent = 0

    def ping(self, i):
        return i in self.pos

    def torque(self, ids, on):
        for i in ids:
            self.torque_on[i] = on

    def sync_goal(self, goals):
        self.sent += 1
        for i, (p, _) in goals.items():
            self.pos[i] = p

    def position(self, i):
        return self.pos[i]

    def status(self, i):
        return Status(self.pos[i], 0, 12.0, 30)

    def write(self, *a):
        pass

    def close(self):
        pass
