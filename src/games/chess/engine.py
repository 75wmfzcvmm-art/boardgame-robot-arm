"""Gegenzug des Roboters: Stockfish, wenn installiert, sonst eine kleine eingebaute Suche.

Stockfish (empfohlen): ``brew install stockfish`` (Mac), ``sudo apt install stockfish`` (Linux/Pi)
oder die Datei von stockfishchess.org in den PATH legen. Gefunden wird es ueber ``shutil.which``
oder die Umgebungsvariable ``STOCKFISH``.

Staerke 1-10: Stockfish mit "Skill Level" 0-20 und 0.1-1 s Bedenkzeit; die eingebaute Suche mit
Tiefe 1-3 und etwas Zufall auf den unteren Stufen (spielt etwa Anfaengerniveau).
"""
from __future__ import annotations

import os
import random
import shutil
import threading
import time

import chess

LEVEL_MIN, LEVEL_MAX = 1, 10
VAL = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
MATE = 100000

# kleine Feldtabellen (Sicht Weiss, a1 = Index 0): Zentrum fuer Springer/Laeufer, Vorruecken fuer Bauern
_CENTER = [min(f, 7 - f) + min(r, 7 - r) for r in range(8) for f in range(8)]
_PAWN_ADV = [0 if r in (0, 7) else (r - 1) * 6 + (4 if 2 <= f <= 5 and r >= 3 else 0)
             for r in range(8) for f in range(8)]


def _evaluate(b: chess.Board) -> int:
    """Bewertung aus Sicht der Seite am Zug (Zentipawn)."""
    s = 0
    for sq, pc in b.piece_map().items():
        idx = sq if pc.color == chess.WHITE else chess.square_mirror(sq)
        v = VAL[pc.piece_type]
        if pc.piece_type in (chess.KNIGHT, chess.BISHOP):
            v += 4 * _CENTER[idx]
        elif pc.piece_type == chess.PAWN:
            v += _PAWN_ADV[idx]
        elif pc.piece_type == chess.KING and len(b.piece_map()) > 12:
            v += 15 if chess.square_rank(idx) == 0 and chess.square_file(idx) in (1, 2, 6) else 0
        s += v if pc.color == chess.WHITE else -v
    return s if b.turn == chess.WHITE else -s


def _ordered(b: chess.Board):
    def key(m):
        if b.is_capture(m):
            victim = b.piece_at(m.to_square)
            return -(VAL[victim.piece_type] if victim else 100) * 10 + VAL[b.piece_at(m.from_square).piece_type] // 100
        return 1 if not m.promotion else -800
    return sorted(b.legal_moves, key=key)


class BuiltinEngine:
    name = "eingebaut"

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def _quiesce(self, b, alpha, beta, depth=0):
        stand = _evaluate(b)
        if stand >= beta or depth > 4:
            return stand
        alpha = max(alpha, stand)
        for m in _ordered(b):
            if not b.is_capture(m):
                continue
            b.push(m)
            v = -self._quiesce(b, -beta, -alpha, depth + 1)
            b.pop()
            if v >= beta:
                return v
            alpha = max(alpha, v)
        return alpha

    def _negamax(self, b, depth, alpha, beta, deadline):
        if b.is_checkmate():
            return -MATE - depth
        if b.is_stalemate() or b.is_insufficient_material() or b.can_claim_threefold_repetition():
            return 0
        if depth == 0 or time.monotonic() > deadline:
            return self._quiesce(b, alpha, beta)
        best = -MATE * 2
        for m in _ordered(b):
            b.push(m)
            v = -self._negamax(b, depth - 1, -beta, -alpha, deadline)
            b.pop()
            best = max(best, v)
            alpha = max(alpha, v)
            if alpha >= beta:
                break
        return best

    def choose(self, board: chess.Board, level: int = 5) -> chess.Move:
        b = board.copy()
        depth = 1 if level <= 2 else 2 if level <= 6 else 3
        deadline = time.monotonic() + 0.6 + 0.4 * level
        scored = []
        for m in _ordered(b):
            b.push(m)
            scored.append((-self._negamax(b, depth - 1, -MATE * 2, MATE * 2, deadline), m))
            b.pop()
        if not scored:
            raise ValueError("kein erlaubter Zug")
        scored.sort(key=lambda t: -t[0])
        noise = {1: 250, 2: 150, 3: 90, 4: 50, 5: 25}.get(level, 0)   # Zentipawn Toleranz
        best = scored[0][0]
        pool = [m for v, m in scored if v >= best - noise and abs(best) < MATE // 2] or [scored[0][1]]
        return self.rng.choice(pool)

    def close(self):
        pass


class StockfishEngine:
    name = "Stockfish"

    def __init__(self, path: str):
        import chess.engine
        self._lock = threading.Lock()
        self.path = path
        self.eng = chess.engine.SimpleEngine.popen_uci(path)

    def choose(self, board: chess.Board, level: int = 5) -> chess.Move:
        import chess.engine
        with self._lock:
            skill = round((level - 1) * 20 / 9)
            self.eng.configure({"Skill Level": skill})
            res = self.eng.play(board, chess.engine.Limit(time=0.1 + 0.1 * level))
        if res.move is None:
            raise ValueError("Stockfish liefert keinen Zug")
        return res.move

    def close(self):
        try:
            self.eng.quit()
        except Exception:
            pass


def find_stockfish() -> str | None:
    p = os.environ.get("STOCKFISH")
    if p and os.path.exists(p):
        return p
    return shutil.which("stockfish")


def make_engine(prefer_stockfish: bool = True):
    path = find_stockfish() if prefer_stockfish else None
    if path:
        try:
            return StockfishEngine(path)
        except Exception:
            pass
    return BuiltinEngine()
