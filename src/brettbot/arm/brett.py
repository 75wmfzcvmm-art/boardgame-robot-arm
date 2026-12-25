"""Wo liegt welches Feld? Und: Figuren aufnehmen und absetzen."""
import math
import numpy as np
from . import kinematik as KI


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
        self.hoch = lage.z + konf["figurhoehe_mm"]["K"] + 15 + konf["greifhoehe_mm"]["K"] + 10
        self.diagonal = lage.dreh + math.radians(45)              # Finger greifen in die Lücken zwischen den Nachbarfiguren

    def _hin(self, x, y, z, richtung=None):
        a6 = KI.rollwinkel(math.atan2(y, x), self.diagonal, richtung)
        self.arm.gerade(x, y, self.hoch, a6); self.arm.gerade(x, y, z, tempo=0.6*self.k["tempo"]); self.arm.nachregeln()

    def _hoch(self): x, y, _ = KI.vorwaerts(self.arm.soll)[:3, 3]; self.arm.gerade(x, y, self.hoch)

    def setze_um(self, von, nach, figur, tisch=False):
        """von, nach: (x, y). tisch=True setzt neben dem Brett auf dem Tisch ab."""
        g = self.k["greifhoehe_mm"][figur.upper()]
        self.arm.oeffnen()
        for versuch in (0, 1):
            self._hin(*von, self.lage.z + g - 3*versuch)
            ok = self.arm.schliessen(); richtung = KI.fingerrichtung(self.arm.soll); self._hoch()
            if ok and self.arm.oeffnung() > 4.0: break
            self.arm.oeffnen()
        else: raise Greiffehler("Die Figur wurde zweimal nicht gegriffen.")
        self._hin(*nach, (self.k["tisch_z_mm"] - self.k["brett_z_mm"] + self.lage.z if tisch else self.lage.z) + g + 0.5, richtung)
        if self.arm.oeffnung() < 4.0: raise Greiffehler("Die Figur ist unterwegs verloren gegangen.")
        self.arm.oeffnen(); self._hoch()

    def blick(self):
        """Kamerahaltung: hoch über der Brettmitte."""
        if np.max(np.abs(self.arm.soll - blickhaltung(self.lage))) < 1e-3: return             # steht schon dort
        x, y = self.lage.welt(20, 0)
        self.arm.gerade(x, y, max(self.hoch, KI.vorwaerts(self.arm.soll)[2, 3]))
        self.arm.zu(blickhaltung(self.lage)); self.arm.nachregeln()

    def grund(self):
        """L-Haltung. Steht der Greifer noch tief (nach einem Abbruch), geht es zuerst senkrecht nach oben."""
        T = KI.vorwaerts(self.arm.soll); x, y, z = T[:3, 3]
        if z < self.hoch - 5:
            if T[2, 0] > -0.985: raise SystemExit("Der Greifer steht tief und schräg über dem Brett. Bitte „brettbot frei“ und den Arm von Hand anheben.")
            self.arm.gerade(x, y, self.hoch)
        self.arm.zu(KI.L_HALTUNG)


def blickhaltung(lage, dx=0, dy=0, dz=0):
    x, y = lage.welt(20 + dx, dy)
    return KI.rueckwaerts(x, y, lage.z + 395 + dz)
