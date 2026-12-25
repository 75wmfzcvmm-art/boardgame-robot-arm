"""Zugerkennung: Welcher erlaubte Zug erklärt den Unterschied zwischen zwei Bildern am besten?

Die Kamera sieht Figuren am Rand schräg, ein König überdeckt dort fast das Nachbarfeld. Deshalb wird nicht je Feld
gezählt. Für jeden erlaubten Zug wird berechnet, welche Fläche sich im Bild ändern müsste, und mit der wirklichen
Änderung verglichen. Unmögliche Züge kommen gar nicht erst vor.
"""
import numpy as np
import cv2
import chess
from .kamera import PX

RADIUS = dict(K=19, Q=18, R=16, B=15, N=16, P=14)            # Figurfuß in mm


def ausrichten(a, b):
    """Schiebt Bild b passgenau über a. Der Arm trifft seine Kamerahaltung nur auf etwa 1 mm genau, sonst leuchten alle Feldkanten."""
    g, h = (cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY), (0, 0), 1.5) for x in (a, b))
    M = np.eye(3, dtype=np.float32)
    try: _, M = cv2.findTransformECC(g, h, M, cv2.MOTION_HOMOGRAPHY, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-5), None, 1)
    except cv2.error: return b
    ecke = np.array([[[0, 0]], [[a.shape[1], 0]], [[0, a.shape[0]]], [[a.shape[1], a.shape[0]]]], np.float32)
    if np.abs(cv2.perspectiveTransform(ecke, M) - ecke).max() > 25: return b            # unglaubwürdig, lieber unverändert
    return cv2.warpPerspective(b, M, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def unterschied(a, b):
    """Helligkeits- und Farbunterschied von 0 bis 1, gleichmäßige Lichtänderungen werden herausgerechnet."""
    b = ausrichten(a, b)
    A, B = (cv2.GaussianBlur(x, (0, 0), 2.0).astype(np.float32) for x in (a, b))
    v = np.median((A + 4)/(B + 4), axis=(0, 1)); B = (B + 4)*v - 4
    d = np.sqrt(((A - B)**2).sum(-1))
    D = np.clip((d - 18)/50, 0, 1).astype(np.float32)
    return cv2.morphologyEx(D, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))      # dünne Kantenreste weg


class Zugerkennung:
    def __init__(self, sicht, hoehen): self.d, self.h, self._m = sicht, hoehen, {}

    def _umriss(self, feld, figur):
        """Fläche in der Draufsicht, die eine Figur auf diesem Feld verdeckt."""
        k = (feld, figur)
        if k not in self._m:
            f = self.d.feld; x, y = (feld % 8 - 3.5)*f, (feld//8 - 3.5)*f; cx, cy, cz = self.d.ort; pts = []
            for z, r in ((0, RADIUS[figur]), (self.h[figur], RADIUS[figur]*0.45)):
                s = cz/(cz - z); w = np.linspace(0, 2*np.pi, 24)
                pts.append(np.stack(self.d.px(cx + (x - cx)*s + r*s*np.cos(w), cy + (y - cy)*s + r*s*np.sin(w)), -1))
            m = np.zeros((self.d.n, self.d.n), np.uint8)
            cv2.fillConvexPoly(m, cv2.convexHull(np.concatenate(pts).astype(np.int32)), 1); self._m[k] = m > 0
        return self._m[k]

    def maske(self, brett, zug):
        nach = brett.copy(); nach.push(zug); m = np.zeros((self.d.n, self.d.n), bool)
        for s in chess.SQUARES:
            a, b = brett.piece_at(s), nach.piece_at(s)
            if a != b:
                for p in (a, b):
                    if p: m |= self._umriss(s, p.symbol().upper())
        return m

    def bewerte(self, vorher, nachher, brett):
        """Rückgabe: (Änderung in cm², [(Punkte, Zug), ...] absteigend). Punkte 1 = passt perfekt."""
        D = unterschied(self.d(vorher), self.d(nachher)); ges = float(D.sum()); out = []
        gesehen = set()
        for z in brett.legal_moves:
            if (z.from_square, z.to_square) in gesehen: continue           # Umwandlungen nur einmal, die Figur wird erfragt
            gesehen.add((z.from_square, z.to_square))
            M = self.maske(brett, z); i = float(D[M].sum()); out.append((i/(ges + M.sum()*0.6 - i*0.6 + 1e-6), z))
        out.sort(key=lambda t: -t[0])
        return ges/PX**2/100, out

    def erkenne(self, vorher, nachher, brett):
        """(Zug oder None, sicher?, Text)"""
        flaeche, r = self.bewerte(vorher, nachher, brett)
        if flaeche < 3: return None, False, "Auf dem Brett hat sich nichts geändert."
        p, z = r[0]; p2 = r[1][0] if len(r) > 1 else 0
        return z, p > 0.25 and p2 < 0.88*p, f"{brett.san(z)} (Punkte {p:.2f}, nächster {p2:.2f})"

    def pruefe(self, vorher, nachher, brett, zug):
        """Hat der Roboter wirklich diesen Zug ausgeführt?"""
        _, r = self.bewerte(vorher, nachher, brett)
        return r[0][1].from_square == zug.from_square and r[0][1].to_square == zug.to_square and r[0][0] > 0.25
