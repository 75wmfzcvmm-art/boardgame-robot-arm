"""Befehle für den Brettspiel-Roboter. Jeder Befehl läuft mit --sim auch ganz ohne Hardware.

  brettbot demo           alles einmal mit dem simulierten Roboter durchspielen
  brettbot pruefen        Servos, Spannungen, Kamera, Stockfish und Kalibrierung prüfen
  brettbot richtungen     Drehrichtung jedes Servos bestimmen
  brettbot nullstellen    L-Haltung und Greifer als Bezug speichern
  brettbot schulter       die beiden Schulterservos aufeinander abgleichen
  brettbot fahre grund    Grundstellung (auch: blick, parken, oder ein Feld wie e4)
  brettbot frei           alle Servos kraftlos schalten (Arm festhalten!)
  brettbot brett          Feinabgleich: fünf Felder mit der Fingerspitze antasten
  brettbot kamera         Livebild mit Schärfewert zum Scharfstellen
  brettbot eichen         Objektiv eichen und Brett im Bild finden (Brett leer)
  brettbot greife e2 e4 P eine Figur umsetzen
  brettbot sieh           Draufsicht als Bild speichern
  brettbot spielen        Partie gegen Stockfish
"""
import argparse, math, random, sys, time
import numpy as np
import chess
from . import konfig
from .arm import kalibrierung as KA, kinematik as KI
from .arm.arm import Arm, Blockiert, ZU
from .arm.brett import Brettlage, Greiffehler, Spieler, blickhaltung
from .arm.bus import IDS, KETTE, NAMEN, oeffne, warnung

PUNKTE = ("a1", "h1", "h8", "a8", "d4")
# Verschiebung gegen die Kamerahaltung: vor, links, hoch (mm), Unterarm drehen, Hand kippen (Grad)
EICHPOSEN = [(0, 0, 0, 0, 0), (-20, 0, -60, 0, 6), (60, 60, -60, 0, -8), (-20, -60, -60, 0, 4), (-40, 80, -90, 0, 0), (20, -50, -30, 14, 2),
             (20, 50, -30, -14, 2), (0, 0, -60, 20, 0), (0, 0, -60, -20, 6), (100, 0, -80, 0, -14)]


class Anlage:
    """Bündelt Hardware oder Simulation, damit alle Befehle beides gleich behandeln."""
    def __init__(self, sim=False, port=None, selbst=False):
        self.sim, self.selbst = sim, selbst; self.konf = konfig.lade(sim); self.kal = konfig.kalibrierung(sim); self.port = port or self.konf["port"]
        self.uhr = time; self._bus = self._kam = None
        if sim:
            from .sim import Welt
            self.welt = Welt(self.konf); self.uhr = self.welt.uhr; self._wiederherstellen()

    def _wiederherstellen(self):
        """Zwischen zwei Aufrufen merkt sich die Simulation, wie die Servos sitzen."""
        import json
        p = konfig.ordner(True) / "welt.json"
        d = json.loads(p.read_text()) if p.exists() else {}
        if d.get("bauart") == konfig.BAUART:
            self.welt.q = np.array(d["q"]); self.welt.g = d["g"]; self.welt.ofs = {int(k): v for k, v in d["ofs"].items()}

    def merke(self):
        if self.sim:
            import json
            (konfig.ordner(True) / "welt.json").write_text(json.dumps(dict(bauart=konfig.BAUART, q=self.welt.q.tolist(), g=self.welt.g, ofs=self.welt.ofs)))

    @property
    def bus(self):
        if self._bus is None:
            from .arm.bus import Bus
            self._bus = Bus(self.welt) if self.sim else oeffne(self.port)
        return self._bus

    @property
    def kamera(self):
        if self._kam is None:
            if self.sim: self._kam = self.welt
            else:
                from .vision.kamera import Kamera
                self._kam = Kamera(self.konf["kamera"])
        return self._kam

    def frag(self, text, was=""):
        if not self.sim: return input(f"\n{text}\n> ")
        if self.selbst and was in ("zug",): return input(f"\n{text}\n> ")
        a = self.welt.hand(was); print(f"{text}  [Simulation{': ' + a if a else ''}]"); return a

    def arm(self, korrigiert=True):
        kal = self.kal if korrigiert else {k: v for k, v in self.kal.items() if not k.startswith("korrektur") and k != "brett"}
        a = Arm(self.bus, kal, self.konf, self.uhr); a.bereit(None if self.sim else self.frag); return a

    def spieler(self):
        if "servos" in self.kal and "brett" not in self.kal: print("Hinweis: Der Feinabgleich fehlt noch („brettbot brett“). Der Arm trifft die Felder nur grob.")
        a = self.arm(); s = Spieler(a, Brettlage(self.konf, self.kal), self.konf); return s

    def speichere(self, neu): self.kal = konfig.speichere(neu, self.sim); print(f"Gespeichert in {konfig.ordner(self.sim)}/kalibrierung.json")

    def auge(self):
        from .vision.kamera import Draufsicht
        from .vision.zug import Zugerkennung
        b = self.kal.get("blick")
        return Zugerkennung(Draufsicht(b["K"], b["dist"], b["rvec"], b["tvec"], self.konf["feld_mm"]), self.konf["figurhoehe_mm"]) if b else None


def pruefen(an, w):
    import shutil
    gut = True
    def z(ok, t): nonlocal gut; gut &= ok; print(("OK     " if ok else "FEHLT  ") + t)
    try:
        bus = an.bus
        for s in IDS:
            st = bus.status(s) or bus.status(s)
            if st is None: z(False, f"Servo {s} {NAMEN[s]}: antwortet nicht"); continue
            f = warnung(s, st); z(not f, f"Servo {s} {NAMEN[s]}: {st['volt']:.1f} V, {st['temp']} °C {f}")
        stumm = [s for s in KETTE if not bus.ping(s)]
        if stumm: print(f"       Kabelkette: Treiber, Servo {', '.join(map(str, KETTE))}. Zuerst das Kabel vor Servo {stumm[0]} prüfen.")
        if bus.ping(9): z(False, "Servo 9 antwortet noch. In V4 ist er übrig, bitte abstecken")
    except (SystemExit, Exception) as e: z(False, f"Servo-Treiber: {e}")
    try: b = an.kamera.bild(); z(True, f"Kamera: {b.shape[1]} × {b.shape[0]}")
    except (SystemExit, Exception) as e: z(False, f"Kamera: {e}")
    p = an.konf.get("stockfish") or shutil.which("stockfish"); z(bool(p), f"Stockfish: {p or 'nicht gefunden, es spielt der einfache Ersatzgegner'}")
    for k, t in (("servos", "Nullstellung (brettbot nullstellen)"), ("schulter", "Schulterservos abgeglichen (brettbot schulter)"), ("brett", "Feinabgleich (brettbot brett)"), ("blick", "Kamera geeicht (brettbot eichen)")): z(k in an.kal, t)
    print("Alles bereit." if gut else "Die Zeilen mit FEHLT zuerst erledigen.")


def richtungen(an, w):
    r = KA.richtungen(an.bus, an.frag, an.uhr); f = KA.auffaellig(r)
    if f: print("Passt nicht zum CAD: " + ", ".join(f"Servo {s} ({NAMEN[s]})" for s in f) + ". Bitte „brettbot richtungen“ noch einmal ausführen und genau hinsehen. "
                "Kommt dasselbe heraus, sitzt der Servo anders herum als geplant. Das Programm fährt mit deinen Antworten.")
    else: print("Alle Drehrichtungen passen zum CAD.")
    an.speichere(dict(richtungen={str(k): v for k, v in r.items()}))


def nullstellen(an, w):
    if "richtungen" not in an.kal: raise SystemExit("Zuerst „brettbot richtungen“.")
    r = {int(k): v for k, v in an.kal["richtungen"].items()}
    c = KA.nullstellen(an.bus, r, an.frag, an.uhr); g = KA.greifer(an.bus, an.frag, an.uhr)
    an.speichere(dict(servos=c, greifer=g, schulter=None, brett=None, korrektur_grad=None, korrektur_nicken_grad=None, blick=None))
    print("Als Nächstes: „brettbot fahre grund --tempo 0.1“, dann „schulter“, „brett“ und „eichen“.")


def schulter(an, w):
    an.frag("Der Arm fährt gleich in die Grundstellung und dann nach vorne über das Brett. Räum das Brett leer.")
    s = an.spieler(); s.grund(); s.arm.gerade(300, 0, s.hoch); d, vor, nach = KA.schulter(s.arm)
    print(f"  Lastunterschied der beiden Schulterservos: vorher {abs(vor):.1f} %, jetzt {abs(nach):.1f} % (Nullpunkte um je {abs(d):.0f} Schritte verschoben)")
    an.speichere(dict(servos=s.arm.kal["servos"], schulter=round(nach, 1))); s.grund()


def _taste():
    import termios, tty
    fd = sys.stdin.fileno(); alt = termios.tcgetattr(fd)
    try: tty.setcbreak(fd); return sys.stdin.read(1)
    finally: termios.tcsetattr(fd, termios.TCSADRAIN, alt)


def _antasten(an, arm, ziel):
    """Mit Tasten, bis die Fingerspitze die Feldmitte berührt. Rückgabe: gemessene Gelenkwinkel."""
    if an.sim:
        for _ in range(12):
            T = KI.vorwaerts(an.welt.q); d = np.array([*an.welt.lage.welt(*ziel), an.welt.lage.z]) - T[:3, 3] - T[:3, 0]*KI.SPITZE
            if np.linalg.norm(d) < 0.6: break
            arm.gerade(*(KI.vorwaerts(arm.soll)[:3, 3] + np.round(d*2)/2)); arm.nachregeln()
        return arm.ist()
    print("  w/s vor/zurück   a/d links/rechts   r/f hoch/runter   1 = 5 mm, 2 = 1 mm, 3 = 0,5 mm   Enter = Spitze berührt die Mitte")
    h = 5.0; weg = dict(w=(1, 0, 0), s=(-1, 0, 0), a=(0, 1, 0), d=(0, -1, 0), r=(0, 0, 1), f=(0, 0, -1))
    while True:
        t = _taste()
        if t in "123": h = {"1": 5.0, "2": 1.0, "3": 0.5}[t]
        elif t in weg:
            try: arm.gerade(*(KI.vorwaerts(arm.soll)[:3, 3] + h*np.array(weg[t]))); arm.nachregeln()
            except ValueError as e: print(" ", e)
        elif t in "\r\n": return arm.ist()


def brett(an, w):
    an.frag("Brett leer räumen und an die Anschläge schieben. Die Feldmitten von " + ", ".join(PUNKTE) + " mit Klebepunkten markieren.")
    arm = an.arm(korrigiert=False); lage = Brettlage(an.konf, {}); arm.zu(KI.L_HALTUNG); arm.greifer(ZU); m = []
    for f in PUNKTE:
        v, l = lage.lokal(chess.parse_square(f)); x, y = lage.welt(v, l)
        print(f"\nFeld {f}"); arm.gerade(x, y, lage.z + 110); arm.gerade(x, y, lage.z + KI.SPITZE + 15)
        m.append((v, l, _antasten(an, arm, (v, l)))); x, y, _ = KI.vorwaerts(arm.soll)[:3, 3]; arm.gerade(x, y, lage.z + 110)
    neu, p = KA.ausgleich(m, an.konf, an.kal)
    for n, x in zip(KA.NAMEN_P, p): print(f"  {n:20s} {x:+.2f}")
    print(f"  Restfehler {neu['rest_mm']:.1f} mm", "(gut)" if neu["rest_mm"] < 2 else "(zu groß: noch einmal antasten, Schrauben an Rädern und Ritzeln prüfen)")
    an.speichere({**neu, "blick": None}); arm.zu(KI.L_HALTUNG); print("Als Nächstes: „brettbot eichen“.")


def fahre(an, w):
    s = an.spieler()
    if w.ziel == "blick": s.blick()
    elif w.ziel == "parken": s.parken()
    else:
        s.grund()
        if w.ziel != "grund":
            x, y = s.lage.feld(chess.parse_square(w.ziel)); s.arm.greifer(ZU); s._reise(x, y, s.arm.soll[5]); s.arm.gerade(x, y, s.lage.z + KI.SPITZE + w.hoehe)
    f = s.arm.nachregeln(); print("Angekommen, Restabweichung je Gelenk in Grad:", np.degrees(f).round(2))
    if an.sim and w.ziel not in ("grund", "blick", "parken"):
        T = KI.vorwaerts(an.welt.q); wx, wy = an.welt.lage.feld(chess.parse_square(w.ziel)); print(f"Simulation: Die Spitze steht {math.hypot(T[0, 3] - wx, T[1, 3] - wy):.1f} mm neben der wahren Feldmitte.")


def frei(an, w):
    an.frag("Halt den Arm fest, er wird gleich kraftlos."); an.bus.momente(IDS, False); print("Alle Servos sind kraftlos.")


def kamera(an, w):
    import cv2
    print("Fenster anklicken, Taste q beendet. Objektiv drehen, bis der Wert am größten ist.")
    while True:
        b = an.kamera.bild(); s = cv2.Laplacian(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        if an.sim: print(f"Schärfe {s:.0f}"); return
        cv2.putText(b, f"Schaerfe {s:.0f}", (40, 80), 0, 2, (0, 80, 255), 4); cv2.imshow("Kamera", cv2.resize(b, None, fx=0.6, fy=0.6))
        if cv2.waitKey(1) & 255 == ord("q"): return


def eichen(an, w):
    from .vision import kamera as KM
    an.frag("Brett ganz leer räumen und gleichmäßig beleuchten. Der Arm fährt danach zehn Stellungen über dem Brett an.")
    s = an.spieler(); s.grund(); s.blick(); B = []
    for i, (dx, dy, dz, a, n) in enumerate(EICHPOSEN):
        q = blickhaltung(s.lage, dx, dy, dz, n); q[3] += math.radians(a)
        s.arm.zu(q); an.uhr.sleep(0.4); B.append(an.kamera.bild()); print(f"  Bild {i + 1} von {len(EICHPOSEN)}: Brett {'erkannt' if KM.ecken(B[-1]) is not None else 'nicht erkannt'}")
    K, d, rms, n = KM.eichen(B, an.konf["feld_mm"]); print(f"  Objektiv geeicht mit {n} Bildern, Fehler {rms:.2f} Bildpunkte", "(gut)" if rms < 1 else "(zu groß, Schärfe und Licht prüfen)")
    s.blick(); leer = an.kamera.bild(); an.frag("Stell jetzt eine Figur auf a1.")
    if an.sim: x, y = an.welt.lage.feld(0); an.welt.figuren = {"R1": dict(p=np.array([x, y, an.welt.lage.z]), h=55)}
    S = KM.brettbezug(leer, an.kamera.bild(), K, d, an.konf["feld_mm"])
    print(f"  Kamera {S.ort[2]:.0f} mm über dem Brett, {S.im_bild*100:.0f} % des Bretts im Bild"); an.speichere(dict(blick=S.daten())); s.grund()


def greife(an, w):
    von, nach = chess.parse_square(w.von), chess.parse_square(w.nach); s = an.spieler()
    if an.sim: b = chess.Board(None); b.set_piece_at(von, chess.Piece.from_symbol(w.figur.upper())); an.welt.aufstellen(b)
    s.grund(); s.setze_um(s.lage.feld(von), s.lage.feld(nach), w.figur); s.grund(); print("Erledigt.")
    if an.sim: print(f"Simulation: Die Figur steht {an.welt.stellung()[1][0]:.1f} mm neben der Feldmitte.")


def sieh(an, w):
    import cv2
    z = an.auge()
    if z is None: raise SystemExit("Zuerst „brettbot eichen“.")
    if an.sim: an.welt.aufstellen(chess.Board())
    s = an.spieler(); s.grund(); s.blick(); cv2.imwrite("draufsicht.png", z.d(an.kamera.bild())); s.grund(); print("Gespeichert als draufsicht.png")


def partie(an, sag=print, seed=None, **kw):
    """Baut eine Partie zusammen. In der Simulation zieht der Mensch von allein oder per Eingabe (--selbst)."""
    from .games.schach import Partie, Einfach
    auge = None if kw.pop("tippen", False) else an.auge(); sp = an.spieler(); sp.grund()
    if an.sim:
        gegner = Einfach(random.Random(seed)); alt = an.frag
        def frag(t, was=""):
            if was == "mensch":
                if an.selbst:
                    while True:
                        e = input("\nDein Zug (z. B. e4): ").strip()
                        try: z = p.b.parse_san(e); break
                        except ValueError: print("Dieser Zug ist nicht erlaubt.")
                else: z = gegner.zug(p.b)
                an.welt.menschenzug(p.b, z); frag.z = z; return ""
            if was == "umwandlung": return chess.piece_symbol(frag.z.promotion)
            if was.startswith("stimmt:"): return "j" if was[7:11] == frag.z.uci()[:4] else "n"
            if was == "zug": return frag.z.uci()
            if was.startswith("tausch:"): an.welt.tausch(chess.Move.from_uci(was[7:])); return ""
            return alt(t, was) if not t.startswith("Hände") else ""
    else: frag = an.frag
    p = Partie(sp, an.konf, frag, sag, an.kamera if auge else None, auge, **kw)
    if an.sim: an.welt.aufstellen(p.b)
    return p


def spielen(an, w):
    if not an.auge() and not w.tippen: print("Die Kamera ist noch nicht geeicht. Du tippst deine Züge deshalb ein.")
    an.frag("Figuren aufstellen. Der Roboter sitzt auf der Seite von " + ("Weiß" if an.konf["roboter_farbe"].startswith("w") else "Schwarz") + ".")
    p = partie(an, tippen=w.tippen); p.spiele(w.zuege); print(p.b)


def demo(an, w):
    """Richtet den simulierten Roboter ein und spielt ein paar Züge."""
    for b in ("richtungen", "nullstellen", "schulter", "brett", "eichen"): print(f"\n=== brettbot {b} ==="); main([b, "--sim"])
    print("\n=== brettbot spielen ==="); main(["spielen", "--sim", "--zuege", str(w.zuege)])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="brettbot", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = argparse.ArgumentParser(add_help=False); g.add_argument("--sim", action="store_true", help="simulierter Roboter"); g.add_argument("--port"); g.add_argument("--tempo", type=float, help="0.1 (sehr langsam) bis 1")
    sub = ap.add_subparsers(dest="befehl", required=True)
    for n in ("pruefen", "richtungen", "nullstellen", "schulter", "brett", "frei", "kamera", "eichen", "sieh"): sub.add_parser(n, parents=[g])
    a = sub.add_parser("demo", parents=[g]); a.add_argument("--zuege", type=int, default=6)
    a = sub.add_parser("fahre", parents=[g]); a.add_argument("ziel"); a.add_argument("--hoehe", type=float, default=10, help="mm der Fingerspitze über dem Brett")
    a = sub.add_parser("greife", parents=[g]); a.add_argument("von"); a.add_argument("nach"); a.add_argument("figur", nargs="?", default="P", help="K Q R B N P")
    a = sub.add_parser("spielen", parents=[g]); a.add_argument("--tippen", action="store_true", help="ohne Kamera, Züge eintippen"); a.add_argument("--selbst", action="store_true", help="in der Simulation selbst ziehen"); a.add_argument("--zuege", type=int, help="nach so vielen Halbzügen aufhören")
    w = ap.parse_args(argv); an = Anlage(w.sim, w.port, getattr(w, "selbst", False))
    if w.tempo: an.konf["tempo"] = min(1.0, max(0.05, w.tempo))
    try: globals()[w.befehl](an, w)
    except KeyboardInterrupt:
        if "servos" in an.kal and an._bus: Arm(an.bus, an.kal, an.konf, an.uhr).halt()
        raise SystemExit("\nAngehalten. Der Arm hält seine Stellung. „brettbot frei“ schaltet ihn kraftlos.")
    except (Blockiert, Greiffehler, ValueError, IOError) as e: raise SystemExit(f"Abbruch: {e}")
    finally:
        if w.befehl != "demo": an.merke()


if __name__ == "__main__": main()
