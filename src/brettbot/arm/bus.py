"""Servobus: Protokoll der Feetech-STS-Servos (STS3215, STS3032) über den USB-Treiber.

Ein Paket ist FF FF | ID | Länge | Befehl | Daten | Prüfsumme. Alle Servos hängen an derselben Leitung und
antworten nur, wenn ihre ID gefragt ist. Werte mit zwei Byte: das niedrige Byte zuerst.
"""
BAUD = 1_000_000
R_ID, R_WMIN, R_WMAX, R_MOMENT, R_BESCHL, R_ZIEL, R_TEMPO, R_LIMIT, R_SPERRE, R_POS, R_VOLT = 5, 9, 11, 40, 41, 42, 46, 48, 55, 56, 62
ALLE = 0xFE                     # Rundruf-ID, darauf antwortet kein Servo

NAMEN = {1: "Basis", 2: "Schulter vorne", 3: "Schulter hinten", 4: "Ellbogen", 5: "Unterarm drehen",
         6: "Nicken", 7: "Rollen", 8: "Greifer", 9: "Ersatz (in V4 übrig)"}
IDS = range(1, 9)               # die acht Servos im Arm
KETTE = (1, 3, 2, 4, 5, 6, 7, 8)     # Reihenfolge der Servos am Kabel, vom Treiber aus
KLEIN = {7, 8, 9}               # STS3032: 4,8 bis 6 V


def paket(sid, befehl, daten=b""):
    k = bytes([sid, len(daten) + 2, befehl]) + bytes(daten)
    return b"\xff\xff" + k + bytes([~sum(k) & 0xFF])


class Bus:
    def __init__(self, ser):
        self.s = ser

    def _frage(self, sid, befehl, daten=b"", n=0):
        self.s.reset_input_buffer()
        p = paket(sid, befehl, daten)
        self.s.write(p); self.s.flush()
        buf = self.s.read(6 + n)
        if buf.startswith(p):                                   # Echo mancher Adapter
            buf = buf[len(p):] + self.s.read(len(p))
        if len(buf) < 6 + n or buf[:2] != b"\xff\xff" or buf[2] != sid: return None
        if (~sum(buf[2:5 + n]) & 0xFF) != buf[5 + n]: return None
        return buf[5:5 + n]

    def ping(self, sid): return self._frage(sid, 1) is not None
    def lies(self, sid, reg, n): return self._frage(sid, 2, bytes([reg, n]), n)
    def schreib(self, sid, reg, *werte): return self._frage(sid, 3, bytes([reg, *werte])) is not None
    def suche(self, ids=range(0, 21)): return [i for i in ids if self.ping(i) or self.ping(i)]

    def position(self, sid, versuche=3):
        for _ in range(versuche):
            d = self.lies(sid, R_POS, 2)
            if d is not None:
                w = d[0] | d[1] << 8
                return -(w & 0x7FFF) if w & 0x8000 else w
        raise IOError(f"Servo {sid} ({NAMEN.get(sid, '?')}) antwortet nicht")

    def sync(self, reg, werte):
        """{Servo: Bytes} in einem einzigen Paket (Sync Write). Alle Servos übernehmen den Wert im selben Augenblick."""
        n = len(next(iter(werte.values()))); d = bytearray([reg, n])
        for sid, w in werte.items(): d += bytes([sid, *w])
        self.s.write(paket(ALLE, 0x83, d)); self.s.flush()

    def ziele(self, soll):
        """Zielposition vieler Servos gleichzeitig. Ein Ziel außerhalb von 0 bis 4095 wird nie gesendet."""
        w = {}
        for sid, p in soll.items():
            p = int(round(p))
            if not 0 <= p <= 4095: raise ValueError(f"Servo {sid}: Ziel {p} liegt außerhalb von 0 bis 4095")
            w[sid] = (p & 255, p >> 8)
        self.sync(R_ZIEL, w)

    def momente(self, ids, an): self.sync(R_MOMENT, {s: (1 if an else 0,) for s in ids})
    def moment(self, sid, an): return self.schreib(sid, R_MOMENT, 1 if an else 0)
    def limit(self, sid, prozent): v = int(prozent*10); return self.schreib(sid, R_LIMIT, v & 255, v >> 8)

    def winkelgrenzen(self, sid, unten=0, oben=4095):
        """Kleinste und größte erlaubte Position dauerhaft im Servo speichern. 0 bis 4095 = keine Begrenzung."""
        if not 0 <= unten < oben <= 4095: raise ValueError(f"Servo {sid}: Grenzen {unten} bis {oben} sind nicht möglich")
        soll = bytes([unten & 255, unten >> 8, oben & 255, oben >> 8])
        if self.lies(sid, R_WMIN, 4) == soll: return
        self.schreib(sid, R_SPERRE, 0); self.schreib(sid, R_WMIN, *soll); self.schreib(sid, R_SPERRE, 1)
        if self.lies(sid, R_WMIN, 4) != soll: raise IOError(f"Servo {sid}: Winkelgrenzen nicht übernommen")

    def mitte_setzen(self, sid):
        """Die jetzige Stellung wird dauerhaft zur Position 2048 (Register 40 = 128). Der Servo ist danach kraftlos.
        Zuerst Kraft aus: Das alte Ziel passt nach dem Verschieben nicht mehr, der Servo würde sonst dorthin springen."""
        import time
        self.moment(sid, False); self.schreib(sid, R_SPERRE, 0); self.schreib(sid, R_MOMENT, 128); time.sleep(0.05)
        self.schreib(sid, R_MOMENT, 0); self.schreib(sid, R_SPERRE, 1)
        p = self.position(sid)
        if abs(p - 2048) > 15: raise IOError(f"Servo {sid}: Mitte nicht übernommen (Position {p} statt 2048)")

    def status(self, sid):
        d = self.lies(sid, R_POS, 8)
        if d is None: return None
        l = d[4] | d[5] << 8                                    # Last: Bit 10 ist die Richtung, der Rest sind Promille
        return dict(pos=d[0] | d[1] << 8, last=(-1 if l & 0x400 else 1)*(l & 0x3FF)/10, volt=d[6]/10, temp=d[7])


def warnung(sid, st):
    if sid in KLEIN: return "ZU HOCH, SOFORT AUSSCHALTEN" if st["volt"] > 6.2 else "zu niedrig" if st["volt"] < 4.6 else ""
    return "zu hoch" if st["volt"] > 12.8 else "zu niedrig" if st["volt"] < 11.0 else ""


def finde_port():
    from serial.tools import list_ports
    p = [x.device for x in list_ports.comports() if x.vid is not None]
    if len(p) != 1: raise SystemExit("Bitte den Anschluss mit --port angeben. Gefunden: " + (", ".join(p) or "keiner"))
    return p[0]


def oeffne(port=None):
    import serial
    return Bus(serial.Serial(port or finde_port(), BAUD, timeout=0.02))
