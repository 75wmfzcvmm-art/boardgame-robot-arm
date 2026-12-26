"""Der Arm als Ganzes: rechnet Gelenkwinkel in Servopositionen um und fährt überwachte Bahnen."""
import math, time
import numpy as np
from . import kinematik as KI
from .bus import IDS, NAMEN, R_BESCHL, R_MOMENT, warnung

SCHRITT = 4096/(2*math.pi)                     # Servoschritte je Radiant
SERVOS = {"basis": (1,), "schulter": (2, 3), "ellbogen": (4,), "unterarm": (5,), "nicken": (6,), "rollen": (7,)}
UEBERSETZUNG = {"basis": 1.0, "schulter": 3.0, "ellbogen": 2.0, "unterarm": 1.0, "nicken": 1.0, "rollen": 1.0}
# Erwartete Drehrichtung: +1, wenn der Gelenkwinkel mit der Servoposition wächst. Herleitung: Laut Datenblatt zählt der STS
# im Uhrzeigersinn hoch (angenommen: Blick auf das Horn). Alle Hörner zeigen in die positive Gelenkachse, das ergibt -1.
# Nur an der Schulter kehrt das Zahnrad die Richtung um. Am Ellbogen rollt das Ritzel auf dem festen Rad ab, da nicht.
# Gefahren wird immer mit den gemessenen Werten aus „brettbot richtungen“, diese hier dienen nur der Gegenprobe.
RICHTUNG_SOLL = {1: -1, 2: 1, 3: 1, 4: -1, 5: -1, 6: -1, 7: -1, 8: 1}
TEMPO = np.radians([60, 30, 45, 60, 90, 120])  # höchste Gelenkgeschwindigkeit je Sekunde bei tempo = 1
GREIFER = 8
ZU, AUF = 3.0, 20.0                            # halbe Fingeröffnung in mm
RITZEL_R = 12.0
TAKT = 0.02
SCHLEPP_MAX = 260                              # Schritte Abstand zwischen Soll und Ist, ab dann gilt der Arm als blockiert
LUFT = 2.0                                     # Grad: So weit liegen die Winkelgrenzen im Servo neben den Gelenkgrenzen


class Blockiert(RuntimeError): pass


class Arm:
    def __init__(self, bus, kal, konf, uhr=time):
        self.bus, self.kal, self.konf, self.uhr = bus, kal, konf, uhr
        self.soll = None
        self.vor = np.zeros(6)                 # Vorhalt aus dem Nachregeln

    # --- Umrechnung ------------------------------------------------------------------------------------------
    def _korr(self): return np.radians([0, *self.kal.get("korrektur_grad", [0, 0]), 0, self.kal.get("korrektur_nicken_grad", 0), 0])

    def zu_servo(self, q):
        """Gelenkwinkel -> {Servo-ID: Position}"""
        out = {}
        for n, w in zip(KI.GELENKE, np.asarray(q) - self._korr()):
            for sid in SERVOS[n]:
                c = self.kal["servos"][str(sid)]
                out[sid] = c["null"] + c["richtung"]*UEBERSETZUNG[n]*SCHRITT*(w - math.radians(c["winkel"]))
        return out

    def von_servo(self, pos):
        q = []
        for n in KI.GELENKE:
            w = []
            for sid in SERVOS[n]:
                c = self.kal["servos"][str(sid)]
                w.append(math.radians(c["winkel"]) + (pos[sid] - c["null"])/(c["richtung"]*UEBERSETZUNG[n]*SCHRITT))
            q.append(sum(w)/len(w))
        return np.array(q) + self._korr()

    def ist(self): return self.von_servo({s: self.bus.position(s) for n in KI.GELENKE for s in SERVOS[n]})

    # --- Ein und aus ----------------------------------------------------------------------------------------
    def bereit(self, frag=None):
        """Kraft einschalten, ohne dass etwas springt: Das Ziel ist zuerst immer die jetzige Stellung.

        frag: Rückfrage vor dem Einschalten. Eine Umdrehung der Schulterservos sind nur 120 Grad am Gelenk. Steht der Arm weit
        außerhalb, liest das Programm einen falschen Winkel, der trotzdem erlaubt aussieht. Das kann nur der Mensch sehen.
        """
        if "servos" not in self.kal: raise SystemExit("Der Arm ist noch nicht kalibriert. Erst „brettbot richtungen“ und „brettbot nullstellen“.")
        self.pruefe_versorgung()
        self.soll = self.ist(); self.vor = np.zeros(6)
        for n, w, (u, o) in zip(KI.GELENKE, np.degrees(self.soll - self._korr()), np.degrees(KI.GRENZEN)):
            if not u - LUFT < w < o + LUFT: raise SystemExit(f"Gelenk {n} steht bei {w:.0f}°, erlaubt sind {u:.0f}° bis {o:.0f}°. Bitte den Arm von Hand dorthin bewegen" + (", den Oberarm schräg nach oben." if n == "schulter" else "."))
        if frag and self.bus.lies(2, R_MOMENT, 1) != b"\x01":                                     # hält der Arm schon, ist die Frage beantwortet
            a, b = np.degrees(self.soll[1:3])
            if not frag(f"Zeigt der Oberarm schräg nach oben und ist der Ellbogen oben? Gelesen: Oberarm {a:.0f}° über der Waagrechten, "
                        f"Unterarm um {-b:.0f}° abgeknickt. (j/n)").strip().lower().startswith("j"):
                raise SystemExit("Nichts eingeschaltet. Bring den Arm von Hand in diese Haltung und starte noch einmal.")
        ids = [s for n in KI.GELENKE for s in SERVOS[n]] + ([GREIFER] if "greifer" in self.kal else [])
        pos = {}
        for s in ids:
            self.bus.limit(s, self.konf["kraft_prozent"] if s != GREIFER else self.konf["greifkraft_prozent"])
            self.bus.schreib(s, R_BESCHL, 0)
            pos[s] = min(4095, max(0, self.bus.position(s)))
        self.bus.ziele(pos); self.bus.momente(ids, True)                    # ein Paket: Beide Schulterservos greifen gleichzeitig

    def frei(self): self.bus.momente(IDS, False); self.soll = None

    def halt(self):
        """Sofort stehen bleiben, die Kraft bleibt an."""
        pos = {s: min(4095, max(0, self.bus.position(s))) for n in KI.GELENKE for s in SERVOS[n]}
        self.bus.ziele(pos); self.soll = self.von_servo(pos); self.vor = np.zeros(6)

    def pruefe_versorgung(self):
        for s in IDS:
            st = self.bus.status(s) or self.bus.status(s)
            if st is None: raise SystemExit(f"Servo {s} ({NAMEN[s]}) antwortet nicht. Kabel und 12 V prüfen.")
            w = warnung(s, st)
            if w.startswith("ZU HOCH") or w == "zu hoch": raise SystemExit(f"Servo {s}: {st['volt']} V ist zu viel. Sofort ausschalten.")
            if st["temp"] > 60: raise SystemExit(f"Servo {s} ist {st['temp']} °C heiß. Bitte abkühlen lassen.")

    # --- Fahren ---------------------------------------------------------------------------------------------
    def fahre(self, pfad, tempo=None, vorhalt=False):
        """Fährt eine Liste von Gelenkstellungen ab: sanft anfahren, gleichmäßig fahren, sanft bremsen.
        vorhalt=True behält den Vorhalt aus dem letzten Nachregeln, sonst klingt er auf der Fahrt ab."""
        P = np.vstack([self.soll, *pfad]); [KI.pruefe_grenzen(q) for q in P[1:]]
        v = TEMPO*(tempo or self.konf["tempo"])
        t = np.concatenate([[0], np.cumsum(np.max(np.abs(np.diff(P, axis=0))/v, axis=1))])
        if t[-1] < 1e-6: return
        dauer = max(0.25, t[-1]*1.6)                                        # Spitze der Glockenkurve bleibt unter v
        n = max(2, int(math.ceil(dauer/TAKT))); ids = list(self.zu_servo(P[0])); schlepp = {}
        start = self.uhr.monotonic()
        for k in range(1, n + 1):
            u = k/n; s = u*u*u*(10 - 15*u + 6*u*u)                          # Quintik: Tempo und Beschleunigung enden bei 0
            q = np.array([np.interp(s*t[-1], t, P[:, j]) for j in range(6)])
            z = self.zu_servo(q + self.vor*(1 if vorhalt else 1 - s)); self.bus.ziele(z); self.soll = q
            i = ids[k % len(ids)]                                           # reihum einen Servo prüfen
            if abs(self.bus.position(i) - z[i]) > SCHLEPP_MAX:
                schlepp[i] = schlepp.get(i, 0) + 1
                if schlepp[i] >= 3: self.halt(); raise Blockiert(f"Servo {i} ({NAMEN[i]}) kommt nicht hinterher. Klemmt etwas?")
            else: schlepp[i] = 0
            self.uhr.sleep(max(0, start + k*TAKT - self.uhr.monotonic()))
        if not vorhalt: self.vor = np.zeros(6)

    def nachregeln(self, genau_grad=0.12, runden=4):
        """Gleicht den Durchhang aus: Weicht die gemessene Stellung ab, wird das Ziel um die Abweichung verschoben."""
        ziel = self.soll.copy()
        for _ in range(runden):
            self.uhr.sleep(0.15); f = ziel - self.ist()
            if np.max(np.abs(f)) < math.radians(genau_grad): break
            self.vor = np.clip(self.vor + 0.8*f, -math.radians(4), math.radians(4))
            self.bus.ziele(self.zu_servo(ziel + self.vor))
        return ziel - self.ist()

    def gerade(self, x, y, z, a6=None, tempo=None, vorhalt=False):
        """Greifpunkt auf gerader Linie zu (x, y, z), Greifer senkrecht."""
        p0 = KI.vorwaerts(self.soll)[:3, 3]; p1 = np.array([x, y, z], float)
        w0 = self.soll[5]; w1 = w0 if a6 is None else a6
        n = max(2, int(np.linalg.norm(p1 - p0)/4)); s = np.linspace(0, 1, n + 1)[1:]
        self.fahre([KI.rueckwaerts(*(p0 + u*(p1 - p0)), w0 + u*(w1 - w0)) for u in s], tempo, vorhalt)

    def zu(self, q, tempo=None): self.fahre([np.asarray(q, float)], tempo)

    # --- Greifer --------------------------------------------------------------------------------------------
    def _g_pos(self, g): c = self.kal["greifer"]; return c["null"] + c["richtung"]*SCHRITT*(g - ZU)/RITZEL_R
    def oeffnung(self): c = self.kal["greifer"]; return ZU + RITZEL_R*(self.bus.position(GREIFER) - c["null"])/(c["richtung"]*SCHRITT)

    def greifer(self, g, zeit=0.6):
        g0 = min(AUF, max(ZU, self.oeffnung())); n = int(zeit/TAKT)
        for k in range(1, n + 1):
            self.bus.ziele({GREIFER: min(4095, max(0, self._g_pos(g0 + (g - g0)*k/n)))}); self.uhr.sleep(TAKT)
        self.uhr.sleep(0.15)

    def oeffnen(self): self.greifer(AUF)

    def schliessen(self):
        """Schließt mit begrenzter Kraft. Rückgabe: True, wenn etwas zwischen den Fingern ist."""
        self.greifer(ZU - 1.0); self.uhr.sleep(0.2)
        return self.oeffnung() > ZU + 1.5
