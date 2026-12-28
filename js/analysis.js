// Partieanalyse mit Stockfish auf dem Geraet. Bewertungsregeln wie in Zugzy (schach-trainer, core/).
import { Chess } from "./vendor/chess.js";

const DEPTH = 12, MOVETIME_MS = 700, TIMEOUT_MS = 20000;
const ENGINE_JS = "engine/stockfish-19-lite-single.js";

const PIECES = { K: "K", Q: "D", R: "T", B: "L", N: "S" };
export const german = (san) => san.replace(/^[KQRBN]/, (p) => PIECES[p]).replace(/=([QRBN])/, (_, p) => `=${PIECES[p]}`);

export const VERDICT = { book: "Theorie", strong: "Stark", solid: "Solide", inaccuracy: "Ungenau", mistake: "Fehler", blunder: "Patzer" };

/** Gewinnchance 0..1 aus Sicht der Seite am Zug (Lichess-Formel). */
export function winChance(cp, mate) {
  if (mate !== undefined) return mate > 0 ? 1 : 0;
  if (cp === undefined) return 0.5;
  return 1 / (1 + Math.exp(-0.00368208 * cp));
}

export function classify({ loss, isBest, book }) {
  if (book) return "book";
  if (isBest || loss <= 0.02) return "strong";
  if (loss <= 0.05) return "solid";
  if (loss <= 0.1) return "inaccuracy";
  return loss <= 0.2 ? "mistake" : "blunder";
}

function moveAccuracy(lossPct, isBest) {
  if (isBest) return 100;
  return Math.min(100, Math.max(0, 103.1668 * Math.exp(-0.04354 * Math.max(0, lossPct)) - 3.1669));
}
function gameAccuracy(list) {
  if (!list.length) return 100;
  const mean = list.reduce((a, b) => a + b, 0) / list.length;
  const harmonic = list.length / list.reduce((a, b) => a + 1 / Math.max(b, 1), 0);
  return (mean + harmonic) / 2;
}

/** "info"-Zeilen lesen: die besten `want` Varianten der tiefsten vollstaendigen Suchtiefe. */
function parseLines(lines, want = 1) {
  const depths = new Map(), latest = new Map();            // Tiefe -> Nr -> Variante; Nr -> Variante
  for (const line of lines) {
    if (!line.startsWith("info ") || !line.includes(" pv ") || / (lower|upper)bound/.test(line)) continue;
    const tok = line.split(/\s+/);
    const num = (k, fallback) => (tok.includes(k) ? Number(tok[tok.indexOf(k) + 1]) : fallback);
    const depth = num("depth"), nr = num("multipv", 1), s = tok.indexOf("score");
    if (s < 0 || depth === undefined) continue;
    const v = { moves: tok.slice(tok.indexOf("pv") + 1) };
    if (tok[s + 1] === "cp") v.cp = Number(tok[s + 2]);
    if (tok[s + 1] === "mate") v.mate = Number(tok[s + 2]);
    if (!depths.has(depth)) depths.set(depth, new Map());
    depths.get(depth).set(nr, v);
    latest.set(nr, v);
  }
  const full = [...depths.keys()].sort((x, y) => y - x).find((d) => depths.get(d).size >= want);
  const best = full === undefined ? latest : depths.get(full);
  const seen = new Set();
  return [...best.entries()].sort((x, y) => x[0] - y[0]).map(([, v]) => v)
    .filter((v) => !seen.has(v.moves[0]) && seen.add(v.moves[0])).slice(0, want);
}

// ------------------------------------------------------------------ Engine
let worker = null, ready = null, queue = Promise.resolve();
const cache = new Map();             // FEN -> Promise der Bewertung

function send(cmd, until, collect) {
  return new Promise((resolve, reject) => {
    const fail = (msg) => { clearTimeout(timer); worker?.terminate(); worker = null; ready = null; reject(new Error(msg)); };
    const timer = setTimeout(() => fail("Stockfish antwortet nicht."), TIMEOUT_MS);
    worker.onerror = () => fail("Stockfish konnte nicht geladen werden.");
    worker.onmessage = (e) => {
      const line = String(e.data);
      collect?.push(line);
      if (line.startsWith(until)) { clearTimeout(timer); resolve(); }
    };
    worker.postMessage(cmd);
  });
}

function boot() {
  if (!ready) {
    worker = new Worker(ENGINE_JS);
    ready = send("uci", "uciok").then(() => send("isready", "readyok"));
  }
  return ready;
}

const TOP = 3, TOP_MOVETIME_MS = 1200;
const topCache = new Map();

/** Stockfish-Auftraege laufen streng nacheinander; je Stellung nur einmal. */
function search(store, fen, multipv, movetime, pick) {
  let p = store.get(fen);
  if (p) return p;
  const job = async () => {
    const game = new Chess(fen);
    if (game.isGameOver()) return pick([]);
    await boot();
    worker.postMessage(`setoption name MultiPV value ${multipv}`);
    worker.postMessage(`position fen ${fen}`);
    const lines = [];
    await send(`go depth ${DEPTH} movetime ${movetime}`, "bestmove", lines);
    return pick(parseLines(lines, Math.min(multipv, game.moves().length)));
  };
  p = queue.then(job, job);
  queue = p.catch(() => {});
  p.catch(() => store.delete(fen));
  store.set(fen, p);
  return p;
}

/** Stellung bewerten: beste Variante. Beendete Partie: null. */
export const analyse = (fen) => search(cache, fen, 1, MOVETIME_MS, (lines) => lines[0] ?? null);
/** Die (bis zu) drei besten Varianten. */
export const topMoves = (fen) => search(topCache, fen, TOP, TOP_MOVETIME_MS, (lines) => lines);

let book = null;
function loadBook() {
  book ??= fetch("engine/openings.json").then((r) => r.json())
    .then((list) => new Map([...list].sort((a, b) => b.uci.length - a.uci.length).map((o) => [o.epd, o.name])))
    .catch(() => { book = null; return new Map(); });
  return book;
}
const epd = (fen) => {                // en passant nur, wenn wirklich schlagbar (wie im Buch)
  const f = fen.split(" ");
  if (f[3] !== "-" && !new Chess(fen).moves({ verbose: true }).some((m) => m.flags.includes("e"))) f[3] = "-";
  return f.slice(0, 4).join(" ");
};

const stmWin = (line, fen) => (line ? winChance(line.cp, line.mate) : new Chess(fen).isCheckmate() ? 0 : 0.5);

/** history: chess.history({ verbose: true }). */
export async function reviewGame(history, onProgress) {
  const names = await loadBook();
  const fens = [history[0].before, ...history.map((m) => m.after)];
  const lines = [];
  for (let i = 0; i < fens.length; i++) {
    lines[i] = await analyse(fens[i]);
    onProgress?.((i + 1) / fens.length);
  }
  const moves = [], accs = { w: [], b: [] };
  let inBook = true, opening = "";
  history.forEach((m, i) => {
    const uci = m.from + m.to + (m.promotion ?? "");
    const best = lines[i]?.moves[0] ?? null;
    const loss = Math.max(0, stmWin(lines[i], fens[i]) - (1 - stmWin(lines[i + 1], fens[i + 1])));
    const isBest = best === uci;
    const key = epd(fens[i + 1]);
    inBook = inBook && names.has(key);
    if (inBook) opening = names.get(key);
    const verdict = classify({ loss, isBest, book: inBook });
    accs[m.color].push(moveAccuracy(loss * 100, isBest || inBook));
    let bestSan = null;
    if (best) {
      const g = new Chess(fens[i]);
      bestSan = german(g.move({ from: best.slice(0, 2), to: best.slice(2, 4), promotion: best[4] }).san);
    }
    moves.push({ ply: i + 1, color: m.color, uci, san: german(m.san), verdict, loss, best, bestSan,
      fenBefore: fens[i], fenAfter: fens[i + 1], ...evaluation(lines[i + 1], fens[i + 1]) });
  });
  return { moves, opening, start: evaluation(lines[0], fens[0]), accuracy: { w: gameAccuracy(accs.w), b: gameAccuracy(accs.b) } };
}

/** Bewertung aus Sicht von Weiss: Gewinnchance (fuer Balken/Verlauf) und Text ("+1,2", "M3", "#"). */
function evaluation(line, fen) {
  const g = new Chess(fen), white = g.turn() === "w";
  if (g.isCheckmate()) return { whiteWin: white ? 0 : 1, text: "#" };
  if (!line) return { whiteWin: 0.5, text: "0,0" };
  const win = winChance(line.cp, line.mate), sign = white ? 1 : -1;
  let text;
  if (line.mate !== undefined) text = (line.mate * sign > 0 ? "M" : "-M") + Math.abs(line.mate);
  else { const v = Math.round((sign * line.cp) / 10) / 10 || 0; text = (v > 0 ? "+" : "") + v.toFixed(1).replace(".", ","); }
  return { whiteWin: white ? win : 1 - win, text };
}

/** Live-Analyse: Bewertung und beste Zuege der Stellung jetzt, dazu das Urteil ueber den letzten Zug. */
export async function liveInfo(history, fen, count = 1) {
  const lines = count > 1 ? await topMoves(fen) : [await analyse(fen)].filter(Boolean);
  const last = history.length ? (await reviewGame(history)).moves.at(-1) : null;
  const moves = lines.map((line) => {
    const uci = line.moves[0];
    const san = german(new Chess(fen).move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] }).san);
    return { uci, san, text: evaluation(line, fen).text };
  });
  return { ...evaluation(lines[0] ?? null, fen), moves, last };
}
