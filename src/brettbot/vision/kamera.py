"""Kamera: Bilder holen, Objektiv eichen, Lage zum Brett bestimmen, Brett senkrecht von oben umrechnen."""
import sys
import numpy as np
import cv2

INNEN = (7, 7)                       # innere Ecken eines Schachbretts
PX = 1.2                             # Bildpunkte je mm in der Draufsicht
RAND = 70.0                          # mm um das Brett herum


class Kamera:
    def __init__(self, nummer=0, breite=1920, hoehe=1080):
        self.c = cv2.VideoCapture(nummer, cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY)
        self.c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.c.set(cv2.CAP_PROP_FRAME_WIDTH, breite); self.c.set(cv2.CAP_PROP_FRAME_HEIGHT, hoehe)
        if not self.c.isOpened(): raise SystemExit(f"Kamera {nummer} lässt sich nicht öffnen. Am Mac: Systemeinstellungen, Datenschutz, Kamera, Terminal erlauben.")

    def bild(self):
        for _ in range(8): self.c.grab()                    # alte Bilder aus dem Puffer werfen
        b = [self.c.read() for _ in range(3)]
        if not all(ok for ok, _ in b): raise SystemExit("Die Kamera liefert kein Bild.")
        return np.mean([x for _, x in b], axis=0).astype(np.uint8)          # drei Bilder mitteln, weniger Rauschen


def ecken(bild):
    g = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    ok, e = cv2.findChessboardCornersSB(g, INNEN, flags=cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY)
    return e.reshape(-1, 2).astype(np.float32) if ok else None


def _raster(feld): return np.array([[(i - 3)*feld, (j - 3)*feld, 0] for j in range(7) for i in range(7)], np.float32)


def eichen(bilder, feld):
    """Brennweite und Verzeichnung aus mehreren Bildern des leeren Bretts. Rückgabe: K, dist, Fehler in Bildpunkten, Anzahl."""
    e = [x for x in map(ecken, bilder) if x is not None]
    if len(e) < 6: raise SystemExit(f"Nur in {len(e)} von {len(bilder)} Bildern wurde das Brett erkannt. Mehr Licht, Brett ganz leer räumen, Schärfe prüfen.")
    h, w = bilder[0].shape[:2]
    K0 = np.array([[w*0.45, 0, w/2], [0, w*0.45, h/2], [0, 0, 1.0]])
    rms, K, d, _, _ = cv2.calibrateCamera([_raster(feld)]*len(e), e, (w, h), K0, None, flags=cv2.CALIB_USE_INTRINSIC_GUESS | cv2.CALIB_ZERO_TANGENT_DIST | cv2.CALIB_FIX_K3)
    return K, d, rms, len(e)


class Draufsicht:
    """Rechnet ein Kamerabild in die Ansicht senkrecht von oben um. Brettsystem: Mitte = 0, X von a nach h, Y von 1 nach 8."""
    def __init__(self, K, dist, rvec, tvec, feld):
        self.K, self.dist = np.asarray(K, float), np.asarray(dist, float)
        self.rvec, self.tvec, self.feld = np.asarray(rvec, float).reshape(3, 1), np.asarray(tvec, float).reshape(3, 1), feld
        self.halb = 4*feld + RAND; self.n = int(2*self.halb*PX)
        a = (np.arange(self.n) + 0.5)/PX - self.halb
        X, Y = np.meshgrid(a, -a)                            # Zeile 0 ist Reihe 8
        p, _ = cv2.projectPoints(np.stack([X, Y, 0*X], -1).reshape(-1, 1, 3).astype(np.float64), self.rvec, self.tvec, self.K, self.dist)
        self.mx, self.my = p.reshape(self.n, self.n, 2).astype(np.float32).transpose(2, 0, 1)
        self.ort = (-cv2.Rodrigues(self.rvec)[0].T @ self.tvec).ravel()     # Kameraposition im Brettsystem

    def __call__(self, bild): return cv2.remap(bild, self.mx, self.my, cv2.INTER_AREA if bild.shape[1] > 2000 else cv2.INTER_LINEAR)
    def px(self, x, y): return (np.asarray(x) + self.halb)*PX, (self.halb - np.asarray(y))*PX
    def daten(self): return dict(K=self.K.tolist(), dist=self.dist.tolist(), rvec=self.rvec.ravel().tolist(), tvec=self.tvec.ravel().tolist())

    @property
    def im_bild(self):
        """Anteil der Brettfläche, der im Kamerabild liegt."""
        h, w = 2*self.K[1, 2], 2*self.K[0, 2]; r = int(RAND*PX)
        x, y = self.mx[r:-r, r:-r], self.my[r:-r, r:-r]
        return float(((x > 0) & (x < w) & (y > 0) & (y < h)).mean())


def brettbezug(leer, mit_a1, K, dist, feld):
    """Lage der Kamera zum Brett. `mit_a1`: dasselbe Bild mit einer Figur auf a1, damit klar ist, wo a1 liegt."""
    e = ecken(leer)
    if e is None: raise SystemExit("Das leere Brett wurde in der Kamerahaltung nicht erkannt.")
    best = None
    for spiegel in (False, True):
        g = e.reshape(7, 7, 2); g = g[:, ::-1] if spiegel else g
        for dreh in range(4):
            q = np.rot90(g, dreh).reshape(-1, 2).astype(np.float32)
            ok, r, t = cv2.solvePnP(_raster(feld), q, K, dist)
            d = Draufsicht(K, dist, r, t, feld)
            if d.ort[2] < 0: continue                        # Kamera läge unter dem Brett
            a, b = d(leer).astype(int), d(mit_a1).astype(int)
            x, y = d.px(-3.5*feld, -3.5*feld); h = int(feld*PX*0.4); s = np.s_[int(y) - h:int(y) + h, int(x) - h:int(x) + h]
            w = np.abs(a[s] - b[s]).mean()
            if best is None or w > best[0]: best = (w, d)
    if best[0] < 4: raise SystemExit("Auf a1 wurde keine Figur erkannt.")
    return best[1]
