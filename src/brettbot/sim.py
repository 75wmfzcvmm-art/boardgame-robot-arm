"""Simulierter Roboter: gleiche Servopakete, gleiche Kamera-Schnittstelle, aber mit absichtlich eingebauten Fehlern.

Der Simulator kennt die wahren Winkel, die Steuerung nicht. Die L-Haltung ist wie von Hand schief eingestellt, das Brett
liegt etwas verschoben, die Arme hängen durch und die Kamera ist leicht verdreht. Dazu kommt das Zahnspiel: Solange der Arm
kraftlos ist, liegen die beiden Schulterritzel an verschiedenen Flanken. So zeigt sich, ob die Kalibrierung hilft.
"""
import math
import numpy as np
import cv2
import chess
from .arm import kinematik as KI
from .arm.arm import SERVOS, UEBERSETZUNG, SCHRITT, GREIFER, RICHTUNG_SOLL, RITZEL_R, ZU, AUF
from .arm.bus import IDS, KLEIN
from .arm.brett import PLATZ, Brettlage
from .vision.zug import RADIUS

RICHTUNG = dict(RICHTUNG_SOLL)                                                # wahr, der Steuerung unbekannt
SPIEL = {2: 6.0, 3: -5.0}                                                     # Schritte, um die ein kraftloses Schulterritzel im Zahnspiel versetzt liegt
STEIF = 8.0                                                                   # Last in Promille je Schritt Regelabweichung
HANDFEHLER = np.radians([0.0, 0.7, -0.6, 0.0, 0.8, 0.0])                      # so schief steht die L-Haltung
DURCHHANG = np.radians([0, -0.35, -0.30, 0, -0.10, 0])
BRETTFEHLER = dict(mitte_x=346.0, mitte_y=-5.0, dreh_grad=0.8, z=13.5)
VMAX = {n: 2.5/i for n, i in UEBERSETZUNG.items()}                            # rad/s am Gelenk


class Uhr:
    def __init__(self): self.t = 0.0; self.takt = []
    def monotonic(self): return self.t
    def sleep(self, s):
        while s > 1e-9:
            d = min(s, 0.01); self.t += d; s -= d
            for f in self.takt: f(d)


class Welt:
    def __init__(self, konf, seed=1):
        self.k = konf; self.rng = np.random.default_rng(seed); self.uhr = Uhr(); self.uhr.takt.append(self.schritt)
        self.q = np.radians([3.0, 75, -80, 2, -70, 4]); self.g = 8.0
        self.lage = Brettlage(konf, dict(brett=BRETTFEHLER)); self.figuren = {}; self.gehalten = None; self.stoesse = []; self.licht = 1.0
        self.reg = {}
        for s in IDS:
            r = bytearray(128); r[5] = s; r[11], r[12] = 0xFF, 15; r[48], r[49] = 0xE8, 3; r[55] = 1; r[62] = 50 if s in KLEIN else 120; r[63] = 27; self.reg[s] = r
        self.ofs = {s: float(self.rng.integers(500, 3500)) for s in self.reg}
        for s in self.reg: self.ofs[s] = (self.ofs[s] - self.horn(s)) % 4096
        self.aus = b""; self.spur = []; self.aufzeichnen = False
        self.uhr.takt.append(self._spur)

    # --- Servos
    def horn(self, s):
        if s == GREIFER: return RICHTUNG[s]*SCHRITT*(self.g - ZU)/RITZEL_R
        for i, n in enumerate(KI.GELENKE):
            if s in SERVOS[n]: return RICHTUNG[s]*UEBERSETZUNG[n]*SCHRITT*self.q[i] + (0 if self.reg[s][40] == 1 else SPIEL.get(s, 0))
    def pos(self, s): return (self.horn(s) + self.ofs[s]) % 4096
    def _wort(self, s, a): r = self.reg[s]; return r[a] | r[a + 1] << 8

    def schritt(self, dt):
        for i, n in enumerate(KI.GELENKE):
            if not all(self.reg[s][40] == 1 for s in SERVOS[n]): continue
            e = np.mean([(self._wort(s, 42) - self.pos(s))/(RICHTUNG[s]*UEBERSETZUNG[n]*SCHRITT) for s in SERVOS[n]]) + DURCHHANG[i]
            self.q[i] += np.clip(e*min(1, dt*25), -VMAX[n]*dt, VMAX[n]*dt)
        if self.reg[GREIFER][40] == 1:
            e = (self._wort(GREIFER, 42) - self.pos(GREIFER))/(RICHTUNG[GREIFER]*SCHRITT)*RITZEL_R; alt = self.g
            self.g = float(np.clip(self.g + np.clip(e*min(1, dt*25), -40*dt, 40*dt), ZU, AUF + 0.5)); self._greifen(alt)
        if self.gehalten is not None:
            T = KI.vorwaerts(self.q); f = self.figuren[self.gehalten]; f["p"] = T[:3, 3] + T[:3, :3] @ f["im_greifer"]
        self._stoss()

    def _greifen(self, alt):
        T = KI.vorwaerts(self.q)
        if self.gehalten is None and self.g < alt:
            for k, f in self.figuren.items():
                v = T[:3, :3].T @ (f["p"] - T[:3, 3])                       # Figurfuß im Greifersystem (X nach unten)
                hals = RADIUS[k[0].upper()]*0.6
                if 5 < v[0] < f["h"] and abs(v[1]) < AUF - 2 and abs(v[2]) < 6 and self.g <= hals:
                    f["im_greifer"] = np.array([v[0], 0.0, v[2]]); self.gehalten = k; break
        if self.gehalten is not None:
            hals = RADIUS[self.gehalten[0].upper()]*0.6
            if self.g > hals + 0.6:
                f = self.figuren[self.gehalten]; b = self._boden(f["p"]); f["fall"] = float(f["p"][2] - b); f["p"][2] = b; self.gehalten = None
            else: self.g = max(self.g, hals)

    def _boden(self, p):
        a = math.radians(-self.lage.dreh); dx, dy = p[0] - self.lage.mx, p[1] - self.lage.my
        c, s = math.cos(-self.lage.dreh), math.sin(-self.lage.dreh); u, v = c*dx - s*dy, s*dx + c*dy; h = 4*self.k["feld_mm"] + 5
        return self.lage.z if abs(u) < h and abs(v) < h else self.lage.z - 15

    def _stoss(self):
        """Berühren Finger oder Kamera eine fremde Figur, oder stößt ein Kopf ans Greifergehäuse?"""
        T = KI.vorwaerts(self.q); unten = T[2, 3] - KI.SPITZE; L = KI.kamera(self.q)[:3, 3]
        for k, f in self.figuren.items():
            if T[2, 3] + PLATZ < f["p"][2] + f["h"] and math.hypot(*(T[:2, 3] - f["p"][:2])) < 15: self.stoesse.append((k, round(self.uhr.t, 2)))   # Kopf am Gehäuse
            if k != self.gehalten and L[2] - 1.5 < f["p"][2] + f["h"] and math.hypot(*(L[:2] - f["p"][:2])) < 8 + 0.6*RADIUS[k[0].upper()]: self.stoesse.append((k, round(self.uhr.t, 2)))
        if unten > self.lage.z + 95: return
        for k, f in self.figuren.items():
            if k == self.gehalten or unten > f["p"][2] + f["h"]: continue
            v = T[:3, :3].T @ (f["p"] - T[:3, 3]); r = RADIUS[k[0].upper()]
            a = max(0, abs(abs(v[1]) - self.g - 5.5) - 5.5); b = max(0, abs(v[2]) - 7)
            innen = abs(v[1]) < self.g and abs(v[2]) < 7
            hoehe = max(0.0, unten - f["p"][2]); rr = r if hoehe < 8 else r*0.65
            if not innen and math.hypot(a, b) < rr - 0.5: self.stoesse.append((k, round(self.uhr.t, 2)))

    # --- serielle Schnittstelle (wie der USB-Treiber)
    def reset_input_buffer(self): self.aus = b""
    def flush(self): pass
    def read(self, n): o, self.aus = self.aus[:n], self.aus[n:]; return o
    def write(self, p):
        assert p[:2] == b"\xff\xff" and (~sum(p[2:-1]) & 255) == p[-1] and p[3] == len(p) - 4
        sid, bef, d = p[2], p[4], p[5:-1]
        if bef == 0x83:
            a, n = d[0], d[1]
            for i in range(2, len(d), n + 1): self.reg[d[i]][a:a + n] = d[i + 1:i + 1 + n]
            return
        if sid not in self.reg: return
        r = self.reg[sid]; a = b""
        if bef == 2:
            v = int(self.pos(sid) + self.rng.integers(-1, 2)) % 4096; r[56], r[57] = v & 255, v >> 8
            l = int(np.clip((self._wort(sid, 42) - self.pos(sid))*STEIF, -1000, 1000)) if r[40] == 1 else 0; l = abs(l) | (0x400 if l < 0 else 0)
            r[60], r[61] = l & 255, l >> 8; a = bytes(r[d[0]:d[0] + d[1]])
        if bef == 3:
            if d[0] == 40 and d[1] == 128: self.ofs[sid] = (2048 - self.horn(sid)) % 4096
            else: r[d[0]:d[0] + len(d) - 1] = d[1:]
        k = bytes([sid, len(a) + 2, 0]) + a; self.aus += b"\xff\xff" + k + bytes([~sum(k) & 255])

    # --- der Mensch
    def hand(self, was):
        L = KI.L_HALTUNG + HANDFEHLER
        if was == "heben:schulter": self.q[1] += math.radians(15)
        elif was == "heben:ellbogen": self.q[2] += math.radians(20)
        elif was == "L": self.q = L.copy()
        elif was == "greifer_halb": self.g = 11.0
        elif was.startswith("richtung:"):
            g = was.split(":")[1]
            if g == "greifer": return "j" if self.g > 11 else "n"
            i = KI.GELENKE.index(g); return "j" if self.q[i] > self._vor[i] else "n"
        self._vor = self.q.copy()
        return ""

    def aufstellen(self, brett):
        self.figuren = {}; n = {}
        for s, p in brett.piece_map().items():
            y = p.symbol(); n[y] = n.get(y, 0) + 1; x, yy = self.lage.feld(s); v = self.rng.uniform(-2.5, 2.5, 2)
            self.figuren[f"{y}{n[y]}"] = dict(p=np.array([x + v[0], yy + v[1], self.lage.z]), h=self.k["figurhoehe_mm"][y.upper()])

    def menschenzug(self, brett, zug):
        """Der Mensch zieht (ungenau) und nimmt geschlagene Figuren selbst vom Brett."""
        from .games.schach import handgriffe
        for h in handgriffe(brett, zug):
            k = self.auf(h[1])
            if h[0] == "raus": del self.figuren[k]
            else: x, y = self.lage.feld(h[2]); v = self.rng.uniform(-4, 4, 2); self.figuren[k]["p"] = np.array([x + v[0], y + v[1], self.lage.z])
        if zug.promotion: self.tausch(zug)

    def tausch(self, zug):
        k = self.auf(zug.to_square); f = self.figuren.pop(k); y = chess.piece_symbol(zug.promotion); y = y.upper() if k[0].isupper() else y
        self.figuren[f"{y}{len(self.figuren) + 50}"] = dict(p=f["p"], h=self.k["figurhoehe_mm"][y.upper()])

    def auf(self, feld):
        x, y = self.lage.feld(feld); r = self.k["feld_mm"]/2
        k = [k for k, f in self.figuren.items() if abs(f["p"][0] - x) < r and abs(f["p"][1] - y) < r]
        assert len(k) == 1, f"{chess.square_name(feld)}: {k}"; return k[0]

    def stellung(self):
        """Was wirklich auf dem Brett steht, und wie weit die Figuren von der Feldmitte entfernt sind."""
        m, ab = {}, []
        for s in chess.SQUARES:
            x, y = self.lage.feld(s)
            for k, f in self.figuren.items():
                d = math.hypot(f["p"][0] - x, f["p"][1] - y)
                if d < 20: m[s] = k[0]; ab.append(d)
        return m, ab

    def _spur(self, dt):
        if self.aufzeichnen and (not self.spur or self.uhr.t - self.spur[-1][0] > 0.05):
            self.spur.append((self.uhr.t, *[round(float(np.degrees(w)), 2) for w in self.q], round(self.g, 2), self.gehalten))

    # --- Kamera
    K = np.array([[612.0, 0, 646], [0, 610.0, 357], [0, 0, 1]]); DIST = np.array([-0.24, 0.05, 0.0, 0.0, 0.0])

    def bild(self):
        W, H = 1280, 720; T = KI.kamera(self.q) @ KI._R("z", math.radians(1.5)) @ KI._R("x", math.radians(1.2))
        R = T[:3, :3].T; t = -R @ T[:3, 3]; rv = cv2.Rodrigues(R)[0]
        def pr(P): return cv2.projectPoints(np.asarray(P, float).reshape(-1, 1, 3), rv, t, self.K, self.DIST)[0].reshape(-1, 2)
        im = np.full((H, W, 3), (92, 110, 128), np.uint8); f = self.k["feld_mm"]; z = self.lage.z
        def poly(v, l, farbe):
            P = [(*self.lage.welt(a, b), z) for a, b in zip(v, l)]; cv2.fillPoly(im, [np.round(pr(P)*16).astype(np.int32)], farbe, cv2.LINE_AA, 4)
        def quad(a, b, c, d, farbe):
            u = np.linspace(0, 1, 6); poly(np.r_[a + (b - a)*u, b + 0*u, b + (a - b)*u, a + 0*u], np.r_[c + 0*u, c + (d - c)*u, d + 0*u, d + (c - d)*u], farbe)
        quad(-4*f - 15, 4*f + 15, -4*f - 15, 4*f + 15, (38, 62, 98))
        for s in chess.SQUARES:
            a, b = self.lage.lokal(s); quad(a - f/2, a + f/2, b - f/2, b + f/2, (150, 200, 226) if (s % 8 + s//8) % 2 else (52, 88, 134))
        c = T[:3, 3]; w = np.linspace(0, 2*np.pi, 28)
        for k, g in sorted(self.figuren.items(), key=lambda kv: -np.hypot(*(kv[1]["p"][:2] - c[:2]))):
            x, y, z0 = g["p"]; r = RADIUS[k[0].upper()]; hell = k[0].isupper(); farbe = np.array((196, 222, 236) if hell else (38, 42, 48), float)
            sch = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(sch, np.round(pr(np.stack([x + 7 + r*1.1*np.cos(w), y + 6 + r*1.1*np.sin(w), 0*w + z0], -1))).astype(np.int32), 60)
            im = (im*(1 - sch[..., None]/255*0.8)).astype(np.uint8)
            prof = [(0, 1), (0.08, 1), (0.16, 0.7), (0.5, 0.48), (0.72, 0.5), (0.8, 0.66), (0.9, 0.6), (1.0, 0.3)]
            for i, ((h0, r0), (h1, r1)) in enumerate(zip(prof[:-1], prof[1:])):
                P = np.concatenate([np.stack([x + r*q*np.cos(w), y + r*q*np.sin(w), 0*w + z0 + g["h"]*h], -1) for h, q in ((h0, r0), (h1, r1))])
                cv2.fillConvexPoly(im, cv2.convexHull(np.round(pr(P)*16).astype(np.int32)), tuple(farbe*(0.72 + 0.28*(i % 3)/2)), cv2.LINE_AA, 4)
        v = self.licht*(1 + self.rng.uniform(-0.05, 0.05))
        return np.clip(im*v + self.rng.normal(0, 4, im.shape), 0, 255).astype(np.uint8)
