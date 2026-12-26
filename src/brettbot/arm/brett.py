"""Wo liegt welches Feld? Und: Figuren aufnehmen und absetzen."""
import math
import numpy as np
from . import kinematik as KI


PLATZ = 21.1                    # mm vom Greifpunkt bis zur Vorderwand des Führungsgehäuses T4-4


class Greiffehler(RuntimeError): pass


class Brettlage:
    """Feldname -> Weltkoordinaten. Der Roboter sitzt auf der Seite seiner Farbe, die eigene Grundreihe liegt vor ihm."""
    def __init__(self, konf, kal):
        self.k = konf; f = konf["feld_mm"]
        b = kal.get("brett", {})
        self.mx = b.get("mitte_x", konf["brett_abstand_mm"] + 4*f); self.my = b.get("mitte_y", 0.0)
        self.dreh = math.radians(b.get("dreh_grad", 0.0)); self.z = b.get("z", konf["brett_z_mm"])
        self.weiss = konf["roboter_farbe"].startswith("w")

    def lokal(self, feld):
        """(vor, links) vom Brettmittelpunkt aus, vom Roboter gesehen."""
        d, r = feld % 8, feld // 8
        f = self.k["feld_mm"]
        return ((r - 3.5)*f, (3.5 - d)*f) if self.weiss else ((3.5 - r)*f, (d - 3.5)*f)

    def welt(self, vor, links):
        c, s = math.cos(self.dreh), math.sin(self.dreh)
        return self.mx + c*vor - s*links, self.my + s*vor + c*links

    def feld(self, feld): return self.welt(*self.lokal(feld))

    def ablage(self, n):
        """Platz für die n-te geschlagene Figur neben dem Brett (Tischhöhe)."""
        v = 1 if self.k["ablage_seite"] == "links" else -1
        x, y = (140 + 50*n, 275) if n < 8 else (140 + 50*(n - 8), 325)
        return x, v*y


class Spieler:
    """Setzt Figuren um. Fährt oben immer so hoch, dass die längste Figur über alle anderen hinwegkommt."""
    def __init__(self, arm, lage, konf):
        self.arm, self.lage, self.k = arm, lage, konf
        # Greifhöhe: Der Kopf muss unter das Greifergehäuse passen, und das Objektiv braucht 5 mm Luft über der höchsten Figur dahinter.
        h = konf["figurhoehe_mm"]; hoechste = max(h.values())
        if konf["kopf_mm"] > PLATZ - 1: raise SystemExit(f"kopf_mm darf höchstens {PLATZ - 1:.0f} sein, sonst stößt die Figur ans Greifergehäuse.")
        self.greif = {f: max(w - konf["kopf_mm"], hoechste + 5 - KI.LINSE) for f, w in h.items()}
        self.hoch = lage.z + hoechste + 12 + max(self.greif.values())       # 12 mm Luft, auch wenn ein König über den anderen fährt
        self._pruefe_reichweite()
        self.diagonal = lage.dreh + math.radians(45)              # Finger greifen in die Lücken zwischen den Nachbarfiguren

    def _pruefe_reichweite(self):
        """In den hinteren Ecken darf der Arm auf den letzten 15 mm tiefer fahren, so nah steht dort keine andere Figur. Sonst nirgends."""
        for f in range(64):
            x, y = self.lage.feld(f); k = 1 - 15/math.hypot(x, y)
            try: KI.rueckwaerts(x*k, y*k, self.hoch)
            except ValueError as e: raise SystemExit(f"Mit diesen Figuren- und Brettmaßen kommt der Arm nicht über alle Felder ({e}). Bitte einstellungen.json und die Lage des Bretts prüfen.")

    def decke(self, x, y, wunsch=None):
        """Reisehöhe (oder die gewünschte Höhe) an dieser Stelle, oder die größte erreichbare Höhe, wenn der Arm dort nicht so hoch kommt."""
        wunsch = wunsch or self.hoch
        def geht(z):
            try: KI.rueckwaerts(x, y, z); return True
            except ValueError: return False
        if geht(wunsch): return wunsch
        u, o = self.lage.z + 60, wunsch
        for _ in range(12): m = (u + o)/2; u, o = (m, o) if geht(m) else (u, m)
        return u

    def _reise(self, x, y, a6):
        """In Reisehöhe über das Brett. Kommt der Arm von weiter oben, sinkt er unterwegs gleichmäßig."""
        p0 = KI.vorwaerts(self.arm.soll)[:3, 3]; w0 = self.arm.soll[5]; n = max(2, int(math.hypot(x - p0[0], y - p0[1])/4)); Q = []
        for u in np.linspace(0, 1, n + 1)[1:]:
            px, py = p0[0] + u*(x - p0[0]), p0[1] + u*(y - p0[1]); z = max(self.hoch, p0[2] + u*(self.hoch - p0[2]))
            Q.append(KI.rueckwaerts(px, py, self.decke(px, py, z), w0 + u*(a6 - w0)))
        self.arm.fahre(Q)

    def _hin(self, x, y, z, richtung=None):
        """Immer von oben: 12 mm über dem Ziel den Durchhang messen und diesen Vorhalt bis unten behalten.
        So laufen alle Zahnräder zuletzt in dieselbe Richtung, und das Zahnspiel fällt jedes Mal gleich aus."""
        a6 = KI.rollwinkel(math.atan2(y, x), self.diagonal, richtung); langsam = 0.6*self.k["tempo"]
        self._reise(x, y, a6); self.arm.gerade(x, y, z + 12, tempo=langsam); self.arm.nachregeln()
        self.arm.gerade(x, y, z, tempo=langsam, vorhalt=True); self.arm.nachregeln(genau_grad=0.25)      # nur noch, wenn unten etwas anders ist

    def _hoch(self): x, y, _ = KI.vorwaerts(self.arm.soll)[:3, 3]; self.arm.gerade(x, y, self.decke(x, y))

    def setze_um(self, von, nach, figur, tisch=False):
        """von, nach: (x, y). tisch=True setzt neben dem Brett auf dem Tisch ab."""
        g = self.greif[figur.upper()]
        self.arm.oeffnen()
        for versuch in (0, 1):
            self._hin(*von, self.lage.z + g + 3*versuch)            # zweiter Versuch höher, tiefer stieße der Kopf an
            ok = self.arm.schliessen(); richtung = KI.fingerrichtung(self.arm.soll); self._hoch()
            if ok and self.arm.oeffnung() > 4.0: g += 3*versuch; break
            self.arm.oeffnen()
        else: raise Greiffehler("Die Figur wurde zweimal nicht gegriffen.")
        self._hin(*nach, (self.k["tisch_z_mm"] - self.k["brett_z_mm"] + self.lage.z if tisch else self.lage.z) + g + 0.5, richtung)
        if self.arm.oeffnung() < 4.0: raise Greiffehler("Die Figur ist unterwegs verloren gegangen.")
        self.arm.oeffnen(); self._hoch()

    def blick(self):
        """Kamerahaltung: hoch über dem Brett, die Hand etwas nach vorne gekippt."""
        q = blickhaltung(self.lage)
        if np.max(np.abs(self.arm.soll - q)) < 1e-3: return                                  # steht schon dort
        if KI.vorwaerts(self.arm.soll)[2, 3] < self.hoch + 20: self.arm.gerade(*KI.vorwaerts(q)[:2, 3], self.hoch)
        self.arm.zu(q); self.arm.nachregeln()

    def parken(self):
        """Zusammengeklappt über dem Rand des Bretts. Hier fällt der Arm beim Ausschalten am wenigsten."""
        self.grund(); self.arm.zu(KI.PARKEN)

    def grund(self):
        """L-Haltung. Steht der Greifer noch tief (nach einem Abbruch), geht es zuerst senkrecht nach oben. Aus der Parkhaltung ist der Weg immer frei."""
        if np.max(np.abs(self.arm.soll - KI.PARKEN)) < math.radians(15): self.arm.zu(KI.L_HALTUNG); return
        T = KI.vorwaerts(self.arm.soll); x, y, z = T[:3, 3]
        if z < self.hoch - 5:
            if T[2, 0] > -0.985: raise SystemExit("Der Greifer steht tief und schräg über dem Brett. Bitte „brettbot frei“ und den Arm von Hand anheben.")
            self._hoch()
        self.arm.zu(KI.L_HALTUNG)


def blickhaltung(lage, dx=0, dy=0, dz=0, kippen=0):
    """Mit senkrechtem Greifer käme die Kamera nicht hoch genug. 14° nach vorne gekippt sieht sie das ganze Brett von fast genau oben."""
    x, y = lage.welt(-80 + dx, dy)
    return KI.rueckwaerts(x, y, lage.z + 395 + dz, neigung=math.radians(14 + kippen))
