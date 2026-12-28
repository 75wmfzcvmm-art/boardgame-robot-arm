// Analyse-Ansicht: Brett, Bewertungsbalken, Verlauf, Zugliste, "Nochmal versuchen".
import { Chess } from "./vendor/chess.js";
import { Board } from "./board.js";
import { analyse, reviewGame, winChance, classify, german, VERDICT } from "./analysis.js";

const $ = (s) => document.querySelector(s);
const ERRORS = ["mistake", "blunder"];

let board = null, data = null, ply = 0, showBest = false, retry = null, sel = null, run = 0;

export async function openReview(history) {
  const mine = ++run;
  board ??= new Board($("#revBoard"), tap);
  data = null; ply = 0; showBest = false; retry = null; sel = null;
  $("#revBody").hidden = true;
  $("#revLoad").hidden = false;
  const progress = (f) => { if (mine === run) { $("#revBar").value = f; $("#revPct").textContent = `${Math.round(f * 100)} %`; } };
  progress(0);
  try {
    const r = await reviewGame(history, progress);
    if (mine !== run) return;
    data = r;
  } catch (e) {
    if (mine === run) $("#revPct").textContent = e.message;
    return;
  }
  $("#revLoad").hidden = true;
  $("#revBody").hidden = false;
  $("#accW").textContent = data.accuracy.w.toFixed(1).replace(".", ",");
  $("#accB").textContent = data.accuracy.b.toFixed(1).replace(".", ",");
  $("#revOpening").textContent = data.opening;
  drawList();
  go(data.moves.length);
}

export function closeReview() { run++; }

function go(p) {
  ply = Math.max(0, Math.min(data.moves.length, p));
  showBest = false; retry = null; sel = null;
  draw();
}

const current = () => (ply ? data.moves[ply - 1] : null);
const moveNo = (m) => m.fenBefore.split(" ")[5];

function draw() {
  const m = current();
  const at = m ?? data.start;
  const fen = retry ? retry.fen : m ? m.fenAfter : data.moves[0].fenBefore;
  const chess = new Chess(fen);
  board.render({ fen, last: !retry && m ? m.uci.slice(0, 4) : null, sel,
    targets: sel ? chess.moves({ square: sel, verbose: true }).map((x) => x.to) : [], check: chess.inCheck() });
  const pct = Math.max(2, Math.min(98, at.whiteWin * 100));
  $("#evalFill").style.width = pct + "%";
  $("#evalText").textContent = at.text;
  drawArrows($("#revArrow"), showBest && m?.best ? [m.best] : []);
  drawGraph();

  const info = $("#revInfo");
  if (retry) info.textContent = retry.feedback ?? "Finde einen besseren Zug: tippe Figur und Zielfeld.";
  else if (!m) info.textContent = "Ausgangsstellung";
  else {
    const better = showBest && m.bestSan && m.best !== m.uci ? ` Besser war ${m.bestSan}.` : "";
    info.textContent = `${moveNo(m)}${m.color === "w" ? "." : "…"} ${m.san}: ${VERDICT[m.verdict]}.${better}`;
  }
  info.dataset.verdict = !retry && m ? m.verdict : "";
  const can = !!m && m.best && m.best !== m.uci && !["book", "strong"].includes(m.verdict);
  $("#bestBtn").disabled = !can;
  $("#retryBtn").disabled = !can;
  for (const b of $("#revList").querySelectorAll("button")) b.classList.toggle("on", +b.dataset.ply === ply);
}

/** Pfeile auf ein Brett-SVG mit viewBox 0 0 8 8 zeichnen; Reihenfolge = Rang (Farben a0, a1, a2). */
export function drawArrows(svg, ucis) {
  const xy = (sq) => ["abcdefgh".indexOf(sq[0]) + 0.5, 8 - +sq[1] + 0.5];
  svg.innerHTML = ucis.map((uci, rank) => {
    const [x1, y1] = xy(uci.slice(0, 2)), [x2, y2] = xy(uci.slice(2, 4));
    const a = Math.atan2(y2 - y1, x2 - x1), head = 0.42;
    const hx = x2 - head * Math.cos(a), hy = y2 - head * Math.sin(a);
    const side = (s) => `${hx + s * 0.24 * Math.sin(a)},${hy - s * 0.24 * Math.cos(a)}`;
    return { length: Math.hypot(x2 - x1, y2 - y1),
      html: `<line class="a${rank}" x1="${x1}" y1="${y1}" x2="${hx}" y2="${hy}"/><polygon class="a${rank}" points="${x2},${y2} ${side(1)} ${side(-1)}"/>` };
  }).sort((p, q) => q.length - p.length).map((p) => p.html).join("");
}

function drawGraph() {
  const pts = [data.start.whiteWin, ...data.moves.map((m) => m.whiteWin)];
  const x = (i) => (i / data.moves.length) * 100, y = (w) => (1 - w) * 40;
  const curve = pts.map((w, i) => `${x(i).toFixed(2)},${y(w).toFixed(2)}`).join(" L");
  const dots = data.moves.filter((m) => ERRORS.includes(m.verdict))
    .map((m) => `<line class="err ${m.verdict}" x1="${x(m.ply)}" x2="${x(m.ply)}" y1="${y(m.whiteWin)}" y2="${y(m.whiteWin)}"/>`).join("");
  $("#revGraph").innerHTML = `<rect width="100" height="40" class="bg"/><path class="area" d="M0,40 L${curve} L100,40 Z"/>` +
    `<line class="mid" x1="0" x2="100" y1="20" y2="20"/><line class="cur" x1="${x(ply)}" x2="${x(ply)}" y1="0" y2="40"/>${dots}`;
}

function drawList() {
  const list = $("#revList");
  list.textContent = "";
  for (const m of data.moves) {
    if (m.color === "w" || m.ply === 1) {
      const n = document.createElement("b");
      n.textContent = moveNo(m) + (m.color === "w" ? "." : "…");
      list.append(n);
    }
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = m.san;
    b.dataset.ply = m.ply;
    b.dataset.verdict = m.verdict;
    b.title = VERDICT[m.verdict];
    b.addEventListener("click", () => go(m.ply));
    list.append(b);
  }
}

/** Nur bei "Nochmal versuchen": eigenen Zug eingeben und bewerten lassen. */
async function tap(sq) {
  if (!retry || retry.busy) return;
  const chess = new Chess(retry.start);
  const mv = sel && chess.moves({ verbose: true }).find((x) => x.from === sel && x.to === sq && (!x.promotion || x.promotion === "q"));
  if (!mv) {
    if (retry.fen !== retry.start) { retry.fen = retry.start; retry.feedback = null; }
    sel = chess.moves({ square: sq }).length && sq !== sel ? sq : null;
    draw();
    return;
  }
  const m = current(), state = retry, mine = run;
  chess.move(mv);
  state.fen = chess.fen(); state.busy = true; state.feedback = "Rechne …"; sel = null;
  draw();
  const line = await analyse(state.fen).catch(() => undefined);
  state.busy = false;
  if (retry !== state || mine !== run) return;
  if (line === undefined) state.feedback = "Stockfish antwortet nicht.";
  else {
    const before = m.color === "w" ? (ply > 1 ? data.moves[ply - 2] : data.start).whiteWin : 1 - (ply > 1 ? data.moves[ply - 2] : data.start).whiteWin;
    const after = 1 - (line ? winChance(line.cp, line.mate) : chess.isCheckmate() ? 0 : 0.5);
    const isBest = mv.from + mv.to + (mv.promotion ?? "") === m.best;
    const loss = Math.max(0, before - after);
    const good = isBest || loss <= 0.05;
    state.feedback = `${german(mv.san)}: ${VERDICT[classify({ loss, isBest, book: false })]}. ${good ? "Gute Lösung!" : "Versuch es noch einmal."}`;
  }
  draw();
}

$("#revFirst").addEventListener("click", () => go(0));
$("#revPrev").addEventListener("click", () => go(ply - 1));
$("#revNext").addEventListener("click", () => go(ply + 1));
$("#revLast").addEventListener("click", () => go(data.moves.length));
$("#errBtn").addEventListener("click", () => {
  const next = data.moves.find((m) => m.ply > ply && ERRORS.includes(m.verdict)) ?? data.moves.find((m) => ERRORS.includes(m.verdict));
  if (next) go(next.ply); else $("#revInfo").textContent = "Keine Fehler oder Patzer in dieser Partie.";
});
$("#bestBtn").addEventListener("click", () => { showBest = !showBest; retry = null; sel = null; draw(); });
$("#retryBtn").addEventListener("click", () => {
  const m = current();
  retry = { start: m.fenBefore, fen: m.fenBefore }; showBest = false; sel = null;
  draw();
});
$("#revGraph").addEventListener("click", (e) => {
  const r = e.currentTarget.getBoundingClientRect();
  go(Math.round(((e.clientX - r.left) / r.width) * data.moves.length));
});
