"""Zug aus Feldaenderungen bestimmen: nur erlaubte Zuege kommen in Frage.

Jeder erlaubte Zug veraendert eine feste Menge Felder (normal 2, en passant 3, Rochade 4).
Bewertung eines Zugs: die schwaechste Aenderung auf seinen Feldern (alle muessen sich geaendert
haben) minus die staerkste Aenderung ausserhalb (dort darf sich nichts getan haben). Hohe Figuren
ueberdecken im Bild teils das Nachbarfeld; deshalb zaehlt ausserhalb nur, was deutlich ueber dem
Rauschen liegt. Ergebnis mit Sicherheit (Abstand zum zweitbesten Zug).
"""
from __future__ import annotations

from dataclasses import dataclass

import chess
import numpy as np

NOISE_MIN = 6.0            # Aenderung, die sicher kein Rauschen ist (Einheiten von square_change)


@dataclass
class MoveGuess:
    move: chess.Move | None
    san: str | None
    score: float
    confidence: float          # 0..1
    changed: list[str]         # Felder mit deutlicher Aenderung
    alternatives: list[tuple[str, float]]
    reason: str = ""

    def to_json(self) -> dict:
        return dict(move=self.move.uci() if self.move else None, san=self.san, score=round(self.score, 1),
                    confidence=round(self.confidence, 2), changed=self.changed,
                    alternatives=[dict(san=s, score=round(v, 1)) for s, v in self.alternatives],
                    reason=self.reason)


def affected_squares(board: chess.Board, mv: chess.Move) -> set[int]:
    s = {mv.from_square, mv.to_square}
    if board.is_en_passant(mv):
        s.add(mv.to_square + (-8 if board.turn == chess.WHITE else 8))
    elif board.is_castling(mv):
        rank = chess.square_rank(mv.from_square)
        if chess.square_file(mv.to_square) == 6:
            s |= {chess.square(7, rank), chess.square(5, rank)}
        else:
            s |= {chess.square(0, rank), chess.square(3, rank)}
    return s


def _noise(c: np.ndarray) -> float:
    med = float(np.median(c))
    mad = float(np.median(np.abs(c - med))) + 1e-6
    return max(NOISE_MIN, med + 4.0 * 1.4826 * mad)


def guess_move(board: chess.Board, change: np.ndarray) -> MoveGuess:
    """``change[file][rank]`` wie ``BoardVision.square_change``."""
    c = {chess.square(f, r): float(change[f, r]) for f in range(8) for r in range(8)}
    vals = np.array(list(c.values()))
    tau = _noise(vals)
    changed = sorted((chess.square_name(s) for s, v in c.items() if v > tau),
                     key=lambda n: -c[chess.parse_square(n)])
    if not changed:
        return MoveGuess(None, None, 0.0, 0.0, [], [], "Keine Aenderung auf dem Brett erkannt")
    scored = []
    for mv in board.legal_moves:
        S = affected_squares(board, mv)
        inside = min(c[s] for s in S)
        outside = max((c[s] for s in c if s not in S), default=0.0)
        score = inside - max(0.0, outside - tau) - 0.25 * max(0.0, tau - inside) * len(S)
        score += 0.05 * sum(c[s] for s in S) / len(S)       # Gleichstand: kraeftigere Aenderung
        scored.append((score, mv))
    scored.sort(key=lambda e: -e[0])
    best_score, best = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    alts = [(board.san(m), s) for s, m in scored[1:4]]
    inside_best = min(c[s] for s in affected_squares(board, best))
    if inside_best < tau:
        return MoveGuess(None, None, best_score, 0.0, changed, [(board.san(best), best_score)] + alts,
                         "Aenderungen passen zu keinem erlaubten Zug")
    conf = float(np.clip((best_score - second) / max(best_score, 1e-6), 0.0, 1.0))
    return MoveGuess(best, board.san(best), best_score, conf, changed, alts)
