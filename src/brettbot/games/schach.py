"""Schach: Regeln über python-chess, Züge von Stockfish, daraus Handgriffe für den Arm."""
import shutil
import chess, chess.engine

WERT = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def handgriffe(brett, zug):
    """Ein Zug als Liste einfacher Handgriffe: ("raus", Feld, Figur) oder ("um", von, nach, Figur)."""
    h = []; f = brett.piece_at(zug.from_square).symbol()
    if brett.is_capture(zug):
        s = zug.to_square if not brett.is_en_passant(zug) else chess.square(chess.square_file(zug.to_square), chess.square_rank(zug.from_square))
        h.append(("raus", s, brett.piece_at(s).symbol()))
    h.append(("um", zug.from_square, zug.to_square, f))
    if brett.is_castling(zug):
        r = chess.square_rank(zug.from_square); kurz = brett.is_kingside_castling(zug)
        h.append(("um", chess.square(7 if kurz else 0, r), chess.square(5 if kurz else 3, r), "R" if brett.turn else "r"))
    return h


class Einfach:
    """Ersatzgegner ohne Stockfish: schaut zwei Halbzüge weit und zählt Material."""
    name = "einfacher Gegner (ohne Stockfish)"
    def __init__(self, zufall=None):
        import random
        self.r = zufall or random.Random()

    def zug(self, b):
        def wert(b): return sum(WERT[p.piece_type]*(1 if p.color == b.turn else -1) for p in b.piece_map().values())
        def antwort(b):
            if b.is_checkmate(): return -1000
            if b.is_game_over(): return 0
            best = -999
            for z in b.legal_moves: b.push(z); best = max(best, -wert(b)); b.pop()
            return best
        k = []
        for z in b.legal_moves: b.push(z); k.append((-antwort(b) + self.r.random()*0.5, z.uci(), z)); b.pop()
        return max(k)[2]

    def ende(self): pass


class Stockfish:
    def __init__(self, pfad, staerke, zeit):
        self.e = chess.engine.SimpleEngine.popen_uci(pfad); self.zeit = zeit; self.name = f"Stockfish, Stärke {staerke} von 20"
        self.e.configure({"Skill Level": max(0, min(20, int(staerke)))})
    def zug(self, b): return self.e.play(b, chess.engine.Limit(time=self.zeit)).move
    def ende(self): self.e.quit()


def gegner(konf):
    p = konf.get("stockfish") or shutil.which("stockfish")
    return Stockfish(p, konf["spielstaerke"], konf["bedenkzeit_s"]) if p else Einfach()


class Partie:
    """Spielablauf. `auge` ist die Zugerkennung oder None (dann werden Züge eingetippt)."""
    def __init__(self, spieler, konf, frag, sag=print, kamera=None, auge=None, engine=None, fen=None):
        self.s, self.k, self.frag, self.sag, self.kam, self.auge = spieler, konf, frag, sag, kamera, auge
        self.b = chess.Board(fen) if fen else chess.Board(); self.engine = engine or gegner(konf)
        self.farbe = chess.WHITE if konf["roboter_farbe"].startswith("w") else chess.BLACK
        self.raus = 0; self.bild = None

    def _foto(self):
        self.s.blick(); return self.kam.bild()

    def fuehre_aus(self, zug):
        L = self.s.lage
        for h in handgriffe(self.b, zug):
            if h[0] == "raus":
                if self.raus >= 15: self.frag(f"Bitte nimm die Figur auf {chess.square_name(h[1])} selbst weg."); continue
                self.s.setze_um(L.feld(h[1]), L.ablage(self.raus), h[2], tisch=True); self.raus += 1
            else: self.s.setze_um(L.feld(h[1]), L.feld(h[2]), h[3])
        if zug.promotion: self.frag(f"Umwandlung: Bitte ersetze den Bauern auf {chess.square_name(zug.to_square)} durch {chess.piece_name(zug.promotion)}.", f"tausch:{zug.uci()}")

    def roboterzug(self):
        z = self.engine.zug(self.b); self.sag(f"Roboter: {self.b.san(z)}")
        self.frag("Hände weg vom Brett, dann Enter.")
        self.fuehre_aus(z)
        if self.auge:
            neu = self._foto()
            if self.bild is not None and not self.auge.pruefe(self.bild, neu, self.b, z):
                self.frag(f"Der Zug {self.b.san(z)} sieht auf dem Kamerabild nicht richtig aus. Bitte stell die Figuren zurecht, dann Enter."); neu = self._foto()
            self.bild = neu
        self.b.push(z)

    def _eingabe(self, text):
        while True:
            t = self.frag(text, "zug").strip()
            for lies in (self.b.parse_san, self.b.parse_uci):
                try: return lies(t)
                except ValueError: pass
            self.sag(f"„{t}“ ist hier kein erlaubter Zug. Beispiel: e4 oder e2e4.")

    def menschenzug(self):
        while True:
            self.frag("Dein Zug. Danach Enter.", "mensch")
            if not self.auge: z = self._eingabe("Welcher Zug war es?"); break
            neu = self._foto(); z, sicher, text = self.auge.erkenne(self.bild, neu, self.b)
            if z is None: self.sag(text); continue
            if not sicher and not self.frag(f"Ich sehe {text}. Stimmt das? (j/n)", f"stimmt:{z.uci()}").strip().lower().startswith("j"):
                z = self._eingabe("Welcher Zug war es?")
            if self.b.piece_type_at(z.from_square) == chess.PAWN and chess.square_rank(z.to_square) in (0, 7):
                t = self.frag("Umwandlung in? (q, r, b, n)", "umwandlung").strip().lower()[:1] or "q"
                z = chess.Move(z.from_square, z.to_square, {"q": 5, "r": 4, "b": 3, "n": 2}.get(t, 5))
            self.bild = neu; break
        self.sag(f"Mensch: {self.b.san(z)}"); self.b.push(z)

    def spiele(self, hoechstens=None):
        self.sag(f"Gegner: {self.engine.name}. Der Roboter spielt {'Weiß' if self.farbe else 'Schwarz'}."); n = 0
        if self.auge: self.bild = self._foto()
        while not self.b.is_game_over(claim_draw=True) and (hoechstens is None or n < hoechstens):
            self.roboterzug() if self.b.turn == self.farbe else self.menschenzug(); n += 1
        self.engine.ende(); self.s.grund(); self.sag(f"Ergebnis: {self.b.result(claim_draw=True)}")
