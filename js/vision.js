// Zugerkennung im Browser: dieselbe Idee wie src/vision (board.py, moves.py), ohne Server.
// Brettkoordinaten in Feldern: u 0..8 von a nach h, v 0..8 von Reihe 1 nach 8.

export const N = 10;                  // Abtastpunkte je Feldkante (nur im ausgewerteten Innenbereich)
const INNER = 0.55;                   // ausgewerteter Anteil der Feldbreite
const NOISE_MIN = 6;
const FILES = "abcdefgh";

/** Homographie Brett (u, v) -> Bildpixel aus den Ecken a1, h1, h8, a8. */
export function homography(corners) {
  const src = [[0, 0], [8, 0], [8, 8], [0, 8]];
  const m = [];
  for (let i = 0; i < 4; i++) {
    const [u, v] = src[i], [x, y] = corners[i];
    m.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x]);
    m.push([0, 0, 0, u, v, 1, -u * y, -v * y, y]);
  }
  for (let c = 0; c < 8; c++) {                       // Gauss mit Pivotsuche
    let p = c;
    for (let r = c + 1; r < 8; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
    [m[c], m[p]] = [m[p], m[c]];
    if (Math.abs(m[c][c]) < 1e-12) return null;
    for (let r = 0; r < 8; r++) {
      if (r === c) continue;
      const f = m[r][c] / m[c][c];
      for (let k = c; k < 9; k++) m[r][k] -= f * m[c][k];
    }
  }
  const h = m.map((row, i) => row[8] / row[i]);
  return (u, v) => {
    const w = h[6] * u + h[7] * v + 1;
    return [(h[0] * u + h[1] * v + h[2]) / w, (h[3] * u + h[4] * v + h[5]) / w];
  };
}

const LIN = new Float32Array(256).map((_, i) => {
  const c = i / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
});
const fLab = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);

/** sRGB -> Lab in der 8-Bit-Skala von OpenCV (L 0..255, a/b um 128). */
function lab(r, g, b, out, i) {
  const R = LIN[r], G = LIN[g], B = LIN[b];
  const x = fLab((0.4124 * R + 0.3576 * G + 0.1805 * B) / 0.95047);
  const y = fLab(0.2126 * R + 0.7152 * G + 0.0722 * B);
  const z = fLab((0.0193 * R + 0.1192 * G + 0.9505 * B) / 1.08883);
  out[i] = (116 * y - 16) * 2.55;
  out[i + 1] = 500 * (x - y) + 128;
  out[i + 2] = 200 * (y - z) + 128;
}

/** Bild (ImageData) entzerrt abtasten: 64 Felder x N x N Punkte x Lab, Helligkeit angeglichen. */
export function sample(image, corners) {
  const map = homography(corners);
  if (!map) return null;
  const { width: W, height: H, data } = image;
  const out = new Float32Array(64 * N * N * 3);
  let i = 0, sum = 0, sum2 = 0;
  for (let f = 0; f < 8; f++) {
    for (let r = 0; r < 8; r++) {
      for (let a = 0; a < N; a++) {
        for (let b = 0; b < N; b++) {
          const [x, y] = map(f + (1 - INNER) / 2 + (INNER * (a + 0.5)) / N, r + (1 - INNER) / 2 + (INNER * (b + 0.5)) / N);
          const xi = Math.min(W - 2, Math.max(1, Math.round(x)));
          const yi = Math.min(H - 2, Math.max(1, Math.round(y)));
          let cr = 0, cg = 0, cb = 0;
          for (let dy = -1; dy <= 1; dy++) {
            for (let dx = -1; dx <= 1; dx++) {
              const p = ((yi + dy) * W + xi + dx) * 4;
              cr += data[p]; cg += data[p + 1]; cb += data[p + 2];
            }
          }
          lab((cr / 9) | 0, (cg / 9) | 0, (cb / 9) | 0, out, i);
          sum += out[i]; sum2 += out[i] * out[i];
          i += 3;
        }
      }
    }
  }
  const n = out.length / 3, mean = sum / n, std = Math.sqrt(Math.max(0, sum2 / n - mean * mean));
  for (let k = 0; k < out.length; k += 3) out[k] = ((out[k] - mean) / (std + 1e-3)) * 40 + 128;
  return out;
}

/** Aenderung je Feld als { e4: Wert }. */
export function squareChange(a, b) {
  const out = {};
  for (let f = 0; f < 8; f++) {
    for (let r = 0; r < 8; r++) {
      let s = 0;
      for (let p = 0; p < N * N; p++) {
        const i = ((f * 8 + r) * N * N + p) * 3;
        s += Math.abs(a[i] - b[i]) + 0.7 * (Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]));
      }
      out[FILES[f] + (r + 1)] = s / (N * N);
    }
  }
  return out;
}

export const isCastle = (mv) => mv.flags.includes("k") || mv.flags.includes("q");
/** Turm bei der Rochade: [von, nach]. */
export const rookSquares = (mv) => (mv.flags.includes("k") ? ["h", "f"] : ["a", "d"]).map((f) => f + mv.from[1]);

export function affected(mv) {
  const s = [mv.from, mv.to];
  const rank = mv.from[1];
  if (mv.flags.includes("e")) s.push(mv.to[0] + rank);
  if (mv.flags.includes("k")) s.push("h" + rank, "f" + rank);
  if (mv.flags.includes("q")) s.push("a" + rank, "d" + rank);
  return s;
}

const median = (v) => {
  const s = [...v].sort((x, y) => x - y), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

/** Welcher erlaubte Zug erklaert die Aenderung am besten? ``chess``: chess.js-Instanz. */
export function guessMove(chess, change) {
  const vals = Object.values(change);
  const med = median(vals), mad = median(vals.map((v) => Math.abs(v - med))) + 1e-6;
  const tau = Math.max(NOISE_MIN, med + 4 * 1.4826 * mad);
  const changed = Object.keys(change).filter((k) => change[k] > tau).sort((a, b) => change[b] - change[a]);
  const none = { move: null, confidence: 0, changed, alternatives: [] };
  if (!changed.length) return none;
  const seen = new Set(), scored = [];
  for (const mv of chess.moves({ verbose: true })) {
    if (mv.promotion && mv.promotion !== "q") continue;        // im Bild nicht unterscheidbar: Dame
    if (seen.has(mv.from + mv.to)) continue;
    seen.add(mv.from + mv.to);
    const S = affected(mv);
    const inside = Math.min(...S.map((k) => change[k]));
    let outside = 0;
    for (const k in change) if (!S.includes(k) && change[k] > outside) outside = change[k];
    let score = inside - Math.max(0, outside - tau) - 0.25 * Math.max(0, tau - inside) * S.length;
    score += (0.05 * S.reduce((t, k) => t + change[k], 0)) / S.length;
    scored.push({ score, inside, move: mv });
  }
  if (!scored.length) return none;
  scored.sort((a, b) => b.score - a.score);
  const [best, second] = scored;
  const alternatives = scored.slice(0, 4).map((e) => e.move);
  if (best.inside < tau) return { ...none, alternatives };
  const confidence = Math.min(1, Math.max(0, (best.score - (second ? second.score : 0)) / Math.max(best.score, 1e-6)));
  return { move: best.move, confidence, changed, alternatives };
}
