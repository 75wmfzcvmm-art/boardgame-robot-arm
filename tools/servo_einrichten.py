#!/usr/bin/env python3
"""Feetech-STS-Servos (STS3215, STS3032) für den Arm V4 einrichten und prüfen. Braucht nur pyserial.

  Servo 1 Basis, 2 Schulter vorne, 3 Schulter hinten, 4 Ellbogen, 5 Unterarm drehen, 6 Nicken (alle STS3215, 12 V),
  7 Rollen, 8 Greifer (STS3032, 5 V). Der neunte Servo aus V3 bleibt als Ersatz liegen.

  pip3 install pyserial
  python3 tools/servo_einrichten.py ports
  python3 tools/servo_einrichten.py suche
  python3 tools/servo_einrichten.py id 1 3        # Servo mit ID 1 bekommt ID 3 (nur EIN Servo am Bus!)
  python3 tools/servo_einrichten.py position 3    # fährt langsam auf 2048 (Mitte), nur mit einem Servo am Bus
  python3 tools/servo_einrichten.py status        # Spannung, Temperatur, Position aller Servos
  python3 tools/servo_einrichten.py limit 40      # Drehmoment aller Servos auf 40 % begrenzen (bis zum Ausschalten)
  python3 tools/servo_einrichten.py frei          # alle Servos kraftlos schalten
  python3 tools/servo_einrichten.py grenzen       # Winkelgrenzen dauerhaft speichern, erst nach „brettbot nullstellen“
  python3 tools/servo_einrichten.py grenzen --aus # Winkelgrenzen wieder löschen
"""
import argparse, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from brettbot.arm.bus import BAUD, NAMEN, R_BESCHL, R_ID, R_LIMIT, R_MOMENT, R_SPERRE, Bus, finde_port, paket, warnung

def neue_id(bus, alt, neu):
    if not 1 <= neu <= 20: raise SystemExit("Die neue ID muss zwischen 1 und 20 liegen.")
    da = bus.suche()
    if da != [alt]: raise SystemExit(f"Abbruch: Am Bus darf nur ein Servo mit ID {alt} hängen. Gefunden: {da or 'keiner'}")
    bus.schreib(alt, R_SPERRE, 0); bus.schreib(alt, R_ID, neu); time.sleep(0.05); bus.schreib(neu, R_SPERRE, 1)
    if bus.suche() != [neu]: raise SystemExit("Die neue ID antwortet nicht. Bitte 'suche' ausführen und noch einmal versuchen.")

def status(bus, sid): return bus.status(sid)

def grenzen(bus, da, aus=False):
    """Schreibt die Gelenkgrenzen als Servopositionen ins EEPROM. Der Servo fährt dann auch bei einem Programmfehler nicht weiter."""
    if aus: b = {i: (0, 4095) for i in da}
    else:
        try: from brettbot import konfig; from brettbot.arm import kalibrierung as KA
        except ImportError as e: raise SystemExit(f"Dafür muss brettbot installiert sein (pip install -e .): {e}")
        kal = konfig.kalibrierung()
        if "servos" not in kal: raise SystemExit("Zuerst „brettbot nullstellen“. Ohne Nullstellung sind die Grenzen nicht bekannt.")
        b = KA.servobereich(kal); fehlt = [i for i in b if i not in da]
        if fehlt: raise SystemExit(f"Servo {fehlt} antwortet nicht. Es wurde nichts geändert.")
    for i, (u, o) in b.items():
        p = bus.position(i); print(f"ID {i}  {NAMEN.get(i, 'unbekannt'):20s} erlaubt {u:4d} bis {o:4d}, steht auf {p}")
        if not u <= p <= o: raise SystemExit("Dieser Servo steht außerhalb. Bitte den Arm von Hand in die L-Haltung drehen und noch einmal. Es wurde nichts geändert.")
    if not input("Diese Werte dauerhaft in den Servos speichern? (j/n) ").strip().lower().startswith("j"): print("Nichts geändert."); return
    for i, (u, o) in b.items(): bus.winkelgrenzen(i, u, o)
    print("Gespeichert und zurückgelesen. „brettbot nullstellen“ löscht die Grenzen wieder, danach diesen Befehl wiederholen.")

def main(argv=None, ser=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port"); sub = ap.add_subparsers(dest="was", required=True)
    for n in ("ports", "suche", "status", "frei"): sub.add_parser(n)
    a = sub.add_parser("id"); a.add_argument("alt", type=int); a.add_argument("neu", type=int)
    a = sub.add_parser("position"); a.add_argument("servo", type=int); a.add_argument("ziel", type=int, nargs="?", default=2048)
    a = sub.add_parser("limit"); a.add_argument("prozent", type=int)
    a = sub.add_parser("grenzen"); a.add_argument("--aus", action="store_true", help="Begrenzung löschen (0 bis 4095)")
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
        if len(da) > 1: raise SystemExit("Abbruch: Bitte nur EINEN Servo anstecken. 2 und 3 greifen in dasselbe Zahnrad und würden gegeneinander arbeiten.")
        if not 0 <= w.ziel <= 4095: raise SystemExit("Das Ziel muss zwischen 0 und 4095 liegen.")
        p = bus.position(w.servo); n = max(1, int(abs(w.ziel - p)/8)); print("fährt ...")
        bus.schreib(w.servo, R_BESCHL, 0); bus.ziele({w.servo: p}); bus.moment(w.servo, True)
        for k in range(1, n + 1): bus.ziele({w.servo: p + (w.ziel - p)*k/n}); time.sleep(0.02)      # etwa 35 Grad/s
        for _ in range(120):
            time.sleep(0.1); st = status(bus, w.servo)
            if st and abs(st["pos"] - w.ziel) < 12: print(f"Position {st['pos']} erreicht."); return
        raise SystemExit("Ziel nicht erreicht. Blockiert etwas?")
    elif w.was == "limit":
        if not 5 <= w.prozent <= 100: raise SystemExit("Bitte 5 bis 100 Prozent angeben.")
        for i in da: print(f"ID {i}:", "ok" if bus.schreib(i, R_LIMIT, w.prozent*10 & 255, w.prozent*10 >> 8) else "keine Antwort")
    elif w.was == "grenzen": grenzen(bus, da, w.aus)
    elif w.was == "frei":
        for i in da: print(f"ID {i}:", "kraftlos" if bus.schreib(i, R_MOMENT, 0) else "keine Antwort")

if __name__ == "__main__": main()
