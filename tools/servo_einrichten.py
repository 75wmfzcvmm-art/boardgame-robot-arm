#!/usr/bin/env python3
"""Feetech-STS-Servos (STS3215, STS3032) einrichten und prüfen. Braucht nur pyserial.

  pip3 install pyserial
  python3 tools/servo_einrichten.py ports
  python3 tools/servo_einrichten.py suche
  python3 tools/servo_einrichten.py id 1 3        # Servo mit ID 1 bekommt ID 3 (nur EIN Servo am Bus!)
  python3 tools/servo_einrichten.py position 3    # fährt langsam auf 2048 (Mitte), nur mit einem Servo am Bus
  python3 tools/servo_einrichten.py status        # Spannung, Temperatur, Position aller Servos
  python3 tools/servo_einrichten.py limit 40      # Drehmoment aller Servos auf 40 % begrenzen (bis zum Ausschalten)
  python3 tools/servo_einrichten.py frei          # alle Servos kraftlos schalten
"""
import argparse, sys, time

BAUD = 1_000_000
NAMEN = {1: "Basis", 2: "Schulter vorne", 3: "Schulter hinten", 4: "Ellbogen A (links)", 5: "Ellbogen B (rechts)",
         6: "Unterarm", 7: "Nicken", 8: "Rollen", 9: "Greifer"}
KLEIN = {7, 8, 9}                      # STS3032: 4,8 bis 6 V
R_ID, R_MOMENT, R_BESCHL, R_LIMIT, R_SPERRE, R_POS, R_VOLT = 5, 40, 41, 48, 55, 56, 62

def paket(sid, befehl, daten=b""):
    k = bytes([sid, len(daten) + 2, befehl]) + bytes(daten)
    return b"\xff\xff" + k + bytes([~sum(k) & 0xFF])

class Bus:
    def __init__(self, ser): self.s = ser
    def _frage(self, sid, befehl, daten=b"", n=0):
        self.s.reset_input_buffer(); p = paket(sid, befehl, daten); self.s.write(p); self.s.flush()
        buf = self.s.read(6 + n)
        if buf.startswith(p): buf = buf[len(p):] + self.s.read(len(p))     # Echo mancher Adapter
        if len(buf) < 6 + n or buf[:2] != b"\xff\xff" or buf[2] != sid: return None
        if (~sum(buf[2:5 + n]) & 0xFF) != buf[5 + n]: return None
        return buf[5:5 + n]
    def ping(self, sid): return self._frage(sid, 1) is not None
    def lies(self, sid, reg, n): return self._frage(sid, 2, bytes([reg, n]), n)
    def schreib(self, sid, reg, *werte): return self._frage(sid, 3, bytes([reg, *werte])) is not None
    def suche(self, ids=range(0, 21)): return [i for i in ids if self.ping(i) or self.ping(i)]

def neue_id(bus, alt, neu):
    if not 1 <= neu <= 20: raise SystemExit("Die neue ID muss zwischen 1 und 20 liegen.")
    da = bus.suche()
    if da != [alt]: raise SystemExit(f"Abbruch: Am Bus darf nur ein Servo mit ID {alt} hängen. Gefunden: {da or 'keiner'}")
    bus.schreib(alt, R_SPERRE, 0); bus.schreib(alt, R_ID, neu); time.sleep(0.05); bus.schreib(neu, R_SPERRE, 1)
    if bus.suche() != [neu]: raise SystemExit("Die neue ID antwortet nicht. Bitte 'suche' ausführen und noch einmal versuchen.")

def status(bus, sid):
    d = bus.lies(sid, R_POS, 8)
    if d is None: return None
    return dict(pos=d[0] | d[1] << 8, volt=d[6] / 10, temp=d[7])

def warnung(sid, st):
    if sid in KLEIN: return "ZU HOCH, SOFORT AUSSCHALTEN" if st["volt"] > 6.2 else "zu niedrig" if st["volt"] < 4.6 else ""
    return "zu hoch" if st["volt"] > 12.8 else "zu niedrig" if st["volt"] < 11.0 else ""

def finde_port():
    from serial.tools import list_ports
    p = [x.device for x in list_ports.comports() if x.vid is not None]
    if len(p) != 1: raise SystemExit("Bitte den Anschluss mit --port angeben. Gefunden: " + (", ".join(p) or "keiner"))
    return p[0]

def main(argv=None, ser=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port"); sub = ap.add_subparsers(dest="was", required=True)
    for n in ("ports", "suche", "status", "frei"): sub.add_parser(n)
    a = sub.add_parser("id"); a.add_argument("alt", type=int); a.add_argument("neu", type=int)
    a = sub.add_parser("position"); a.add_argument("servo", type=int); a.add_argument("ziel", type=int, nargs="?", default=2048)
    a = sub.add_parser("limit"); a.add_argument("prozent", type=int)
    w = ap.parse_args(argv)
    if w.was == "ports":
        from serial.tools import list_ports
        for x in list_ports.comports(): print(x.device, x.description)
        return
    if ser is None:
        import serial
        ser = serial.Serial(w.port or finde_port(), BAUD, timeout=0.02)
    bus = Bus(ser)
    if w.was == "id":
        neue_id(bus, w.alt, w.neu); print(f"Fertig: ID {w.neu} ({NAMEN.get(w.neu, '?')}). Jetzt beschriften."); return
    da = bus.suche()
    if not da: raise SystemExit("Kein Servo antwortet. 12 V an? Jumper am Treiber auf B? Stecker richtig herum?")
    if w.was in ("suche", "status"):
        for i in da:
            st = status(bus, i)
            print(f"ID {i:2d}  {NAMEN.get(i, 'unbekannt'):20s}" + (f" {st['volt']:4.1f} V  {st['temp']:3d} °C  Position {st['pos']:4d}  {warnung(i, st)}" if st else " Lesefehler"))
    elif w.was == "position":
        if w.servo not in da: raise SystemExit(f"Servo {w.servo} antwortet nicht. Gefunden: {da}")
        if len(da) > 1: raise SystemExit("Abbruch: Bitte nur EINEN Servo anstecken. 2+3 und 4+5 hängen über Riemen zusammen und würden gegeneinander arbeiten.")
        if not 0 <= w.ziel <= 4095: raise SystemExit("Das Ziel muss zwischen 0 und 4095 liegen.")
        t = 400                                                             # Schritte/s, etwa 35 Grad/s
        bus.schreib(w.servo, R_BESCHL, 20, w.ziel & 255, w.ziel >> 8, 0, 0, t & 255, t >> 8); print("fährt ...")
        for _ in range(120):
            time.sleep(0.1); st = status(bus, w.servo)
            if st and abs(st["pos"] - w.ziel) < 12: print(f"Position {st['pos']} erreicht."); return
        raise SystemExit("Ziel nicht erreicht. Blockiert etwas?")
    elif w.was == "limit":
        if not 5 <= w.prozent <= 100: raise SystemExit("Bitte 5 bis 100 Prozent angeben.")
        for i in da: print(f"ID {i}:", "ok" if bus.schreib(i, R_LIMIT, w.prozent*10 & 255, w.prozent*10 >> 8) else "keine Antwort")
    elif w.was == "frei":
        for i in da: print(f"ID {i}:", "kraftlos" if bus.schreib(i, R_MOMENT, 0) else "keine Antwort")

if __name__ == "__main__": main()
