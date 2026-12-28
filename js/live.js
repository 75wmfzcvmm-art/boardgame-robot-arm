// Live-Zugerkennung mit der Handykamera. Alles laeuft auf dem Geraet, es wird nichts gesendet.
import { Chess } from "./vendor/chess.js";
import { Board } from "./board.js";
import { homography, sample, squareChange, guessMove, affected, isCastle, rookSquares } from "./vision.js";
import { analyse, german, liveInfo, VERDICT } from "./analysis.js";
import { openReview, closeReview, drawArrows } from "./review.js";
import { Editor, checkPosition } from "./editor.js";

const $ = (s) => document.querySelector(s);
const TICK_MS = 120;
const MOVING = 5;            // Aenderung eines Feldes zwischen zwei Bildern: Bewegung im Bild
const STILL_TICKS = 3;       // so viele neue Bilder muss das Bild ruhig sein
const SAME = 3;              // darunter gilt das Brett als unveraendert (Referenz nachfuehren)
const TOO_MANY = 12;         // mehr geaenderte Felder: Hand im Bild oder Handy verschoben
const SURE = 0.15;           // Mindestsicherheit, um einen Zug von selbst zu uebernehmen
const CASTLE_TICKS = 25;     // Rochade, von der nur der Koenig zu sehen ist: so lange auf den Turm warten
const SLOW_TICKS = 12;       // unklare Bilder erst nach so langer Ruhe (eine verharrende Hand sieht sonst wie ein Zug aus)

const video = $("#cam"), svg = $("#overlay"), macView = $("#camMac");
// "?quelle=mac": die Bilder kommen von mac_kamera.py (z. B. iPhone als Kamera 0), nicht vom Browser
const MAC = new URLSearchParams(location.search).get("quelle") === "mac";
const source = MAC ? macView : video;
const srcW = () => (MAC ? macView.width : video.videoWidth);
const srcH = () => (MAC ? macView.height : video.videoHeight);
let macOk = false, macSeq = 0, seenSeq = -1;
const work = document.createElement("canvas");
const ctx = work.getContext("2d", { willReadFrequently: true });
const refShot = document.createElement("canvas");   // Bild zum Vergleichsstand (fuer die Aufnahme)
let samples = [];                    // Trainingsmaterial: je Zug Bild davor und danach
const positions = [];                // ... und je Spielbeginn ein Bild mit bekannter Stellung
const editor = new Editor();
$("#ownPos").addEventListener("change", (e) => { $("#editor").hidden = !e.target.checked; });
for (const type of ["click", "change"]) {          // alte Fehlermeldung oben wegnehmen, sobald die Stellung passt
  $("#editor").addEventListener(type, () => {
    if ($("#status").classList.contains("bad") && !checkPosition(editor.fen())) status("Stellung passt. Tippe „Los geht’s“.");
  });
}
const chess = new Chess();

let corners = loadCorners();         // a1, h1, h8, a8 als Anteil von Breite/Hoehe
let running = false, timer = null;
let ref = null, prev = null, still = 0, pending = null;
let paused = false;                  // nach "Zurueck": nichts von selbst uebernehmen
let announced = false;               // "Erkannt: ..." bleibt stehen, bis sich wieder etwas bewegt
let liveKey = null, liveArrows = [];  // Live-Analyse: gezeigte Stellung und beste Zuege
let sel = null, marked = [];

const board = new Board($("#board"), onSquare);

function loadCorners() {
  try {
    const c = JSON.parse(localStorage.getItem("arm.live.corners"));
    if (Array.isArray(c) && c.length === 4) return c;
  } catch { /* privat */ }
  return [[0.2, 0.78], [0.8, 0.78], [0.72, 0.28], [0.28, 0.28]];
}
function saveCorners() {
  try { localStorage.setItem("arm.live.corners", JSON.stringify(corners)); } catch { /* privat */ }
}

function status(text, kind = "") {
  const el = $("#status");
  el.textContent = text;
  el.className = "live-status " + kind;
}

// ================================================================== Kamera
function today() { return new Date().toLocaleDateString("sv-SE").replaceAll("-", "."); }
const savedCam = () => { try { return localStorage.getItem("arm.live.camera"); } catch { return null; } };

/** Kamera oeffnen: die gewaehlte, sonst die hintere (Handy) bzw. die Standardkamera. */
async function openStream(deviceId) {
  const size = { width: { ideal: 1920 }, height: { ideal: 1080 } };
  const want = deviceId ? { deviceId: { exact: deviceId } } : { facingMode: { ideal: "environment" } };
  if (video.srcObject) video.srcObject.getTracks().forEach((t) => t.stop());
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { ...want, ...size } });
  } catch (e) {
    if (!deviceId || e.name === "NotAllowedError") throw e;       // gemerkte Kamera ist nicht mehr da
    stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, ...size } });
  }
  video.srcObject = stream;
  await video.play();
  setupZoom(stream.getVideoTracks()[0]);
  await listCameras(stream);
}

function setupZoom(track) {
  const range = track?.getCapabilities?.().zoom;
  $("#zoomPick").hidden = !range || !(range.max > range.min);
  if (!range) return;
  const input = $("#zoom");
  input.min = range.min;
  input.max = Math.min(range.max, range.min * 6);
  input.value = track.getSettings().zoom ?? range.min;
  input.oninput = () => track.applyConstraints({ advanced: [{ zoom: +input.value }] }).catch(() => {});
}

async function listCameras(stream) {
  if (!navigator.mediaDevices.enumerateDevices) return;
  const cams = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
  const track = stream.getVideoTracks()[0];
  const active = track && track.getSettings ? track.getSettings().deviceId : null;
  const select = $("#camSel");
  select.textContent = "";
  cams.forEach((d, i) => {
    const o = new Option(d.label || `Kamera ${i + 1}`, d.deviceId);
    o.selected = d.deviceId === active;
    select.append(o);
  });
  $("#camPick").hidden = cams.length < 2;
}

$("#camSel").addEventListener("change", async (e) => {
  try {
    await openStream(e.target.value);
    try { localStorage.setItem("arm.live.camera", e.target.value); } catch { /* privat */ }
    drawOverlay();
    status("Kamera gewechselt. Ecken prüfen.");
  } catch (err) {
    status("Kamera startet nicht: " + err.message, "bad");
  }
});

/** Bilder von mac_kamera.py holen und anzeigen; laeuft dauernd. */
async function macFrame() {
  const r = await fetch("frame.jpg", { cache: "no-store" });
  if (!r.ok) throw new Error("kein Bild");
  const img = await createImageBitmap(await r.blob());
  const resized = macView.width !== img.width || macView.height !== img.height;
  if (resized) { macView.width = img.width; macView.height = img.height; }
  macView.getContext("2d").drawImage(img, 0, 0);
  img.close();
  macSeq++;
  if (resized) drawOverlay();
}

async function macLoop() {
  try {
    await macFrame();
    if (!macOk) { macOk = true; still = 0; prev = null; }
  } catch {
    macOk = false;
    status("Kein Bild vom Mac-Programm. Läuft mac_kamera.py noch?", "bad");
  }
  setTimeout(macLoop, 60);
}

let camOn = false;
function showSetup() {
  camOn = true;
  $("#camBtn").hidden = true;
  $("#view").hidden = false;
  $("#setup").hidden = false;
  status("Ziehe die vier Punkte auf die Ecken der Felder.");
  wake();
  drawOverlay();
}

async function startCamera() {
  if (MAC) {
    video.hidden = true;
    macView.hidden = false;
    try { await macFrame(); macOk = true; } catch { status("Kein Bild vom Mac-Programm. Läuft mac_kamera.py?", "bad"); return; }
    showSetup();
    macLoop();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    status("Die Kamera geht nur über https://. Öffne die Seite über GitHub Pages.", "bad");
    return;
  }
  try {
    await openStream(savedCam());
  } catch (e) {
    status(e.name === "NotAllowedError" ? "Kamerazugriff wurde abgelehnt. In den Browser-Einstellungen erlauben."
      : "Kamera startet nicht: " + e.message, "bad");
    return;
  }
  video.addEventListener("resize", drawOverlay);
  showSetup();
}
$("#camBtn").addEventListener("click", startCamera);
if (MAC) {
  $("#privacy").textContent = "Das Kamerabild bleibt auf deinem Mac und wird nirgendwohin gesendet.";
  startCamera();
}

async function wake() {
  try { if ("wakeLock" in navigator && !document.hidden) await navigator.wakeLock.request("screen"); } catch { /* egal */ }
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && video.srcObject) { wake(); video.play().catch(() => {}); still = 0; prev = null; }
});

function frame() {
  const W = srcW(), H = srcH();
  if (!W || (MAC && !macOk)) return null;
  const s = Math.min(1, 800 / Math.max(W, H));
  work.width = Math.round(W * s);
  work.height = Math.round(H * s);
  ctx.drawImage(source, 0, 0, work.width, work.height);
  const px = corners.map(([x, y]) => [x * work.width, y * work.height]);
  return sample(ctx.getImageData(0, 0, work.width, work.height), px);
}

// ================================================================== Ecken und Gitter
const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs) => {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
};

function drawOverlay() {
  const W = srcW() || 1, H = srcH() || 1;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.textContent = "";
  const px = corners.map(([x, y]) => [x * W, y * H]);
  const map = homography(px);
  if (!map) return;
  const unit = Math.max(W, H) / 100;
  for (const name of marked) {
    const f = "abcdefgh".indexOf(name[0]), r = +name[1] - 1;
    const pts = [map(f, r), map(f + 1, r), map(f + 1, r + 1), map(f, r + 1)];
    svg.append(el("polygon", { points: pts.join(" "), class: "mark" }));
  }
  for (let i = 0; i <= 8; i++) {
    for (const [a, b] of [[map(i, 0), map(i, 8)], [map(0, i), map(8, i)]]) {
      svg.append(el("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], class: "grid", "stroke-width": unit * 0.18 }));
    }
  }
  if (running) {
    liveArrows.map((uci, rank) => ({ uci, rank, length: Math.hypot(...[0, 1].map((i) => uci.charCodeAt(i) - uci.charCodeAt(i + 2))) }))
      .sort((p, q) => q.length - p.length)         // kuerzere zuletzt, damit keiner verschwindet
      .forEach((p) => cameraArrow(map, unit, p.uci, p.rank));
    return;
  }
  ["a1", "h1", "h8", "a8"].forEach((name, i) => {
    const [x, y] = px[i];
    const g = el("g", { class: "handle", "data-i": i });
    g.append(el("circle", { cx: x, cy: y, r: unit * 4.5, class: "grab" }));
    g.append(el("circle", { cx: x, cy: y, r: unit * 0.6, class: "dot" }));
    const t = el("text", { x, y: y - unit * 2, "font-size": unit * 3.2 });
    t.textContent = name;
    g.append(t);
    svg.append(g);
  });
}

/** Einen Zugpfeil perspektivisch in das Kamerabild zeichnen. */
function cameraArrow(map, unit, uci, rank) {
  const centre = (sq) => map("abcdefgh".indexOf(sq[0]) + 0.5, +sq[1] - 0.5);
  const [x1, y1] = centre(uci.slice(0, 2)), [x2, y2] = centre(uci.slice(2, 4));
  const a = Math.atan2(y2 - y1, x2 - x1), head = unit * 3, wide = unit * 1.7;
  const hx = x2 - head * Math.cos(a), hy = y2 - head * Math.sin(a);
  svg.append(el("line", { x1, y1, x2: hx, y2: hy, class: `best-line a${rank}`, "stroke-width": unit * 1.1 }));
  svg.append(el("polygon", { class: `best-head a${rank}`,
    points: `${x2},${y2} ${hx + wide * Math.sin(a)},${hy - wide * Math.cos(a)} ${hx - wide * Math.sin(a)},${hy + wide * Math.cos(a)}` }));
}

// Ziehen ist relativ: der Punkt springt nicht unter den Finger, der ihn sonst verdeckt.
let drag = null;
svg.addEventListener("pointerdown", (e) => {
  const g = e.target.closest(".handle");
  if (!g) return;
  e.preventDefault();
  svg.setPointerCapture(e.pointerId);
  const i = +g.dataset.i;
  drag = { i, x: e.clientX, y: e.clientY, start: [...corners[i]] };
});
svg.addEventListener("pointermove", (e) => {
  if (!drag) return;
  const box = svg.getBoundingClientRect();
  const clamp = (v) => Math.min(1, Math.max(0, v));
  corners[drag.i] = [clamp(drag.start[0] + (e.clientX - drag.x) / box.width),
                     clamp(drag.start[1] + (e.clientY - drag.y) / box.height)];
  drawOverlay();
});
for (const type of ["pointerup", "pointercancel"]) svg.addEventListener(type, () => { if (drag) saveCorners(); drag = null; });

$("#rotateBtn").addEventListener("click", () => {
  corners = [corners[3], corners[0], corners[1], corners[2]];
  saveCorners();
  drawOverlay();
});

// ================================================================== Erkennung
$("#startBtn").addEventListener("click", () => {
  const f = frame();
  if (!f) { status("Noch kein Kamerabild", "bad"); return; }
  if ($("#ownPos").checked) {
    const fen = editor.fen(), problem = checkPosition(fen);
    if (problem) { status(problem, "bad"); return; }
    chess.load(fen);
  } else {
    chess.reset();
  }
  setRef(f); prev = null; still = 0; pending = null; paused = false; announced = false; marked = [];
  samples = [];
  positions.push({ fen: chess.fen(), corners: corners.map((c) => [...c]), image: work.toDataURL("image/jpeg", 0.85) });
  audio ??= window.AudioContext ? new AudioContext() : null;
  running = true;
  $("#lastBtn").hidden = true;
  $("#setup").hidden = true;
  $("#game").hidden = false;
  drawOverlay();
  renderBoard();
  status("Bereit. Mach deinen Zug.", "ok");
  clearInterval(timer);
  timer = setInterval(tick, TICK_MS);
});

$("#cornersBtn").addEventListener("click", () => {
  running = false;
  clearInterval(timer);
  marked = [];
  $("#setup").hidden = false;
  $("#game").hidden = true;
  drawOverlay();
  if (chess.history().length) editor.setFen(chess.fen());     // zum Weiterspielen: "Eigene Stellung"
  status("Ecken prüfen, dann „Los geht’s“. Zum Weiterspielen „Eigene Stellung“ einschalten.");
});

/** Vergleichsstand setzen; das zugehoerige Bild liegt gerade in "work". */
function setRef(features) {
  ref = features;
  refShot.width = work.width;
  refShot.height = work.height;
  refShot.getContext("2d").drawImage(work, 0, 0);
}

function tick() {
  if (paused) return;
  if (MAC) {
    if (macSeq === seenSeq) return;              // noch kein neues Bild
    seenSeq = macSeq;
  }
  const cur = frame();
  if (!cur) return;
  const moving = !prev || Math.max(...Object.values(squareChange(prev, cur))) > MOVING;
  prev = cur;
  if (moving) {
    if (still >= STILL_TICKS || still === 0) status("Bewegung im Bild …");
    still = 0;
    pending = null;
    announced = false;
    return;
  }
  if (++still < STILL_TICKS) return;
  const change = squareChange(ref, cur);
  if (Math.max(...Object.values(change)) < SAME) {
    setRef(cur);                                 // unveraendert: Licht nachfuehren
    pending = null;
    if (!announced) status(chess.isGameOver() ? "Partie beendet." : "Bereit. Mach deinen Zug.", "ok");
    return;
  }
  const g = guessMove(chess, change);
  if (castling(change, g.changed, cur)) return;
  // "extra": geaenderte Felder, die nicht zum Zug gehoeren (bei einer Hand mehrere, sonst keine)
  const extra = g.move ? g.changed.filter((k) => !affected(g.move).includes(k)).length : 0;
  const likely = g.move && g.confidence >= SURE && (extra <= 2 || g.confidence >= 0.35);
  const clean = likely && extra <= 1 && g.confidence >= 0.5;
  if (g.changed.length > TOO_MANY) {
    status("Zu viel verändert: Hand im Bild oder Handy verschoben?", "bad");
  } else if (likely) {
    if (!clean && still < SLOW_TICKS) { pending = null; return; }
    const key = g.move.from + g.move.to;
    if (pending === key) apply(g.move, cur, `${Math.round(g.confidence * 100)} % sicher`);
    else pending = key;                          // erst beim zweiten gleichen Ergebnis uebernehmen
    return;
  } else if (g.changed.length) {
    status(g.move ? "Nicht sicher. Tippe deinen Zug unten auf dem Brett an." : "Kein erlaubter Zug erkannt.", "bad");
  } else if (!announced) {
    status("Bereit. Mach deinen Zug.", "ok");
  }
  pending = null;
}

/**
 * Die Rochade sind zwei Handgriffe, dazwischen ist das Bild ruhig. Behandelt:
 * Turm zuerst (wurde schon als Turmzug uebernommen), Koenig zuerst, und ein Turm, den die Kamera kaum sieht.
 * true: hier erledigt, keine normale Zugerkennung.
 */
function castling(change, changed, cur) {
  if (!changed.length) return false;
  const outside = (mv) => changed.filter((k) => !affected(mv).includes(k)).length;
  const kingMoved = (mv) => changed.includes(mv.from) && changed.includes(mv.to);
  const twice = (key, run) => { if (pending === key) run(); else pending = key; return true; };
  const last = chess.history({ verbose: true }).at(-1);

  if (last?.piece === "r") {                     // Turm zuerst: jetzt kommt der Koenig dazu
    const castle = new Chess(last.before).moves({ verbose: true })
      .find((m) => isCastle(m) && rookSquares(m).join() === [last.from, last.to].join());
    if (castle && kingMoved(castle) && outside(castle) <= 1) {
      return twice("turm" + castle.to, () => {
        chess.undo();
        const rookSample = samples.pop();
        apply(castle, cur, "Rochade");
        if (rookSample) samples.at(-1).before = rookSample.before;
      });
    }
  }
  if (last && isCastle(last) && changed.every((k) => affected(last).includes(k))) {
    setRef(cur);                                 // der Turm kommt nach: nur das Vergleichsbild erneuern
    pending = null;
    return true;
  }
  const castle = chess.moves({ verbose: true }).find((m) => isCastle(m) && kingMoved(m) && outside(m) <= 2);
  if (!castle) return false;
  const rookSeen = rookSquares(castle).every((k) => changed.includes(k));
  if (!rookSeen && still < CASTLE_TICKS) {
    pending = null;
    status("Rochade? Setz noch den Turm.");
    return true;
  }
  return twice("rochade" + castle.to, () => apply(castle, cur, "Rochade"));
}

function apply(move, cur, note) {
  const mv = chess.move({ from: move.from, to: move.to, promotion: "q" });
  samples.push({ move: mv.lan, san: mv.san, fen: mv.before, how: note === "angetippt" ? "angetippt" : "erkannt",
    corners: corners.map((c) => [...c]), before: refShot.toDataURL("image/jpeg", 0.85), after: work.toDataURL("image/jpeg", 0.85) });
  setRef(cur);
  prev = cur;                    // sonst gilt nach "Zurueck" das alte Bild als Bewegung
  announced = true;
  paused = false;
  pending = null;
  sel = null;
  marked = affected(mv);
  drawOverlay();
  renderBoard();
  const end = chess.isCheckmate() ? " · Matt" : chess.isDraw() ? " · Remis" : chess.inCheck() ? " · Schach" : "";
  status(`Erkannt: ${german(mv.san)}${end} (${note})`, "ok");
  remember();
  beep();
}

/** Partie merken (Neuladen) und die neue Stellung schon im Hintergrund bewerten. */
function remember() {
  try {
    const start = chess.history({ verbose: true })[0]?.before ?? chess.fen();
    localStorage.setItem("arm.live.game", JSON.stringify({ start, moves: chess.history() }));
    localStorage.setItem("arm.live.date", today());
  } catch { /* privat */ }
  analyse(chess.fen()).catch(() => {});
}

let audio = null;
function beep() {
  if (!audio || !$("#soundOn").checked) return;
  audio.resume();
  const o = audio.createOscillator(), g = audio.createGain();
  o.frequency.value = chess.inCheck() ? 1320 : 880;
  g.gain.setValueAtTime(0.25, audio.currentTime);
  g.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.18);
  o.connect(g).connect(audio.destination);
  o.start();
  o.stop(audio.currentTime + 0.2);
}

$("#undoBtn").addEventListener("click", () => {
  if (!chess.undo()) return;
  if (samples.length) samples.at(-1).how = "falsch";       // wertvoll zum Verbessern
  remember();
  paused = true;                 // sonst wuerde derselbe Zug sofort wieder erkannt
  marked = []; sel = null;
  drawOverlay();
  renderBoard();
  status("Zurückgenommen. Tippe den richtigen Zug an, oder stell die Figur zurück und tippe „Brett merken“.");
});
$("#rememberBtn").addEventListener("click", () => {
  const f = frame();
  if (!f) return;
  setRef(f); prev = null; still = 0; pending = null; paused = false; marked = [];
  drawOverlay();
  status("Brett gemerkt.", "ok");
});

function onSquare(sq) {
  if (!running) return;
  const moves = chess.moves({ verbose: true });
  const mv = sel && moves.find((m) => m.from === sel && (m.to === sq || (isCastle(m) && rookSquares(m)[0] === sq)));
  if (mv) { const f = frame(); if (f) apply(mv, f, "angetippt"); return; }
  sel = moves.some((m) => m.from === sq) && sq !== sel ? sq : null;
  renderBoard();
}

function renderBoard() {
  const last = chess.history({ verbose: true }).at(-1);
  board.render({
    fen: chess.fen(), last: last ? last.from + last.to : null, sel,
    targets: sel ? chess.moves({ square: sel, verbose: true }).map((m) => m.to) : [], check: chess.inCheck(),
  });
  $("#turnText").textContent = chess.turn() === "w" ? "Weiß am Zug" : "Schwarz am Zug";
  updateLive();
  const hist = $("#history");
  hist.textContent = "";
  const h = chess.history({ verbose: true });
  $("#analyseBtn").disabled = !h.length;
  $("#saveRow").hidden = !h.length;
  $("#trainBtn").disabled = !samples.length && !positions.length;
  for (let i = 0; i < h.length; i++) {
    const black = h[i].color === "b";              // eine eigene Stellung kann mit Schwarz beginnen
    const li = document.createElement("li");
    const n = document.createElement("b");
    n.textContent = h[i].before.split(" ")[5] + (black ? "…" : ".");
    let text = german(h[i].san);
    if (!black && h[i + 1]) text += " " + german(h[++i].san);
    li.append(n, text);
    hist.append(li);
  }
}

// ================================================================== Live-Analyse
try {
  $("#liveOn").checked = localStorage.getItem("arm.live.analysis") === "1";
  $("#topOn").checked = localStorage.getItem("arm.live.top3") === "1";
} catch { /* privat */ }
function liveChanged() {
  try {
    localStorage.setItem("arm.live.analysis", $("#liveOn").checked ? "1" : "0");
    localStorage.setItem("arm.live.top3", $("#topOn").checked ? "1" : "0");
  } catch { /* privat */ }
  updateLive();
}
$("#liveOn").addEventListener("change", () => { if (!$("#liveOn").checked) $("#topOn").checked = false; liveChanged(); });
$("#topOn").addEventListener("change", () => { if ($("#topOn").checked) $("#liveOn").checked = true; liveChanged(); });

function showArrows(ucis) {
  liveArrows = ucis;
  drawArrows($("#liveArrow"), ucis);
  drawOverlay();
}

/** Nach jeder neuen Stellung: Balken, Urteil ueber den letzten Zug, beste Zuege als Pfeile. */
async function updateLive() {
  const on = $("#liveOn").checked, count = $("#topOn").checked ? 3 : 1;
  const key = on ? `${count} ${chess.history().length} ${chess.fen()}` : null;
  if (key === liveKey) return;
  liveKey = key;
  showArrows([]);
  const info = $("#liveInfo"), list = $("#liveTop");
  list.textContent = "";
  $("#liveEval").hidden = info.hidden = !on;
  list.hidden = !on || count === 1;
  if (!on) return;
  info.textContent = "Stockfish rechnet …";
  info.dataset.verdict = "";
  let r;
  try {
    r = await liveInfo(chess.history({ verbose: true }), chess.fen(), count);
  } catch (e) {
    if (liveKey === key) { info.textContent = e.message; liveKey = null; }
    return;
  }
  if (liveKey !== key) return;                   // inzwischen wurde weitergezogen
  $("#liveFill").style.width = Math.max(2, Math.min(98, r.whiteWin * 100)) + "%";
  $("#liveText").textContent = r.text;
  const m = r.last;
  const judged = m ? `${m.san}: ${VERDICT[m.verdict]}.${["inaccuracy", "mistake", "blunder"].includes(m.verdict) && m.bestSan ? ` Besser war ${m.bestSan}.` : ""} ` : "";
  info.textContent = judged + (count === 1 && r.moves.length ? `Bester Zug jetzt: ${r.moves[0].san}` : "");
  info.dataset.verdict = m ? m.verdict : "";
  if (count > 1) {
    r.moves.forEach((mv, rank) => {
      const li = document.createElement("li");
      li.className = `a${rank}`;
      li.innerHTML = `<i>${rank + 1}</i><b></b><span></span>`;
      li.children[1].textContent = mv.san;
      li.children[2].textContent = mv.text;
      list.append(li);
    });
  }
  showArrows(r.moves.map((mv) => mv.uci));
}

// ================================================================== Analyse und Aufnahme
let reviewed = chess;                // Partie, die gerade analysiert wird
let wasPaused = false;

function showReview(game) {
  reviewed = game;
  wasPaused = paused;
  paused = true;                     // waehrend der Analyse keine Zuege uebernehmen
  for (const id of ["#view", "#game", "#setup", "#camBtn", "#lastBtn", "#status"]) $(id).hidden = true;
  $("#review").hidden = false;
  openReview(game.history({ verbose: true }));
  window.scrollTo(0, 0);
}

$("#analyseBtn").addEventListener("click", () => showReview(chess));
$("#backBtn").addEventListener("click", () => {
  closeReview();
  $("#review").hidden = true;
  $("#status").hidden = false;
  if (running) {
    paused = wasPaused; prev = null; still = 0;
    $("#view").hidden = false; $("#game").hidden = false;
  } else {
    $("#lastBtn").hidden = false;
    if (camOn) { $("#view").hidden = false; $("#setup").hidden = false; }
    else $("#camBtn").hidden = false;
  }
});
let savedDate = null;
const saved = (() => {
  try {
    const data = JSON.parse(localStorage.getItem("arm.live.game"));
    if (!data) return null;
    const old = Array.isArray(data);                          // frueher: nur die Zuege ab Grundstellung
    const game = old ? new Chess() : new Chess(data.start);
    for (const san of old ? data : data.moves) game.move(san);
    return game.history().length ? game : null;
  } catch { return null; }
})();
if (saved) {
  try { savedDate = localStorage.getItem("arm.live.date"); } catch { /* privat */ }
  $("#lastBtn").hidden = false;
  editor.setFen(saved.fen());
}
$("#lastBtn").addEventListener("click", () => showReview(saved));

/** Datei uebergeben: am Handy ueber "Teilen", sonst als Download. */
async function deliver(file) {
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file] }); } catch { /* abgebrochen */ }
    return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(file);
  a.download = file.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

const stamp = () => new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-");
$("#trainBtn").addEventListener("click", () =>
  deliver(new File([JSON.stringify({ version: 1, samples, positions })], `schach-training-${stamp()}.json`, { type: "application/json" })));

/** PGN der offenen Partie (in der Analyse: der analysierten). */
function pgnText() {
  const source = $("#review").hidden ? chess : reviewed;
  const game = new Chess(source.history({ verbose: true })[0]?.before ?? source.fen());
  for (const san of source.history()) game.move(san);
  const result = game.isCheckmate() ? (game.turn() === "w" ? "0-1" : "1-0") : game.isDraw() ? "1/2-1/2" : "*";
  const tags = { Event: "Partie am Brett", Site: "?", Date: (source === saved && savedDate) || today(), Round: "-",
    White: "Weiss", Black: "Schwarz", Result: result };
  for (const [k, v] of Object.entries(tags)) game.header(k, v);
  return `${game.pgn()}${game.pgn().endsWith(result) ? "" : " " + result}\n`;
}
for (const b of document.querySelectorAll(".pgn-save")) {
  b.addEventListener("click", () => deliver(new File([pgnText()], `partie-${stamp()}.pgn`, { type: "text/plain" })));
}
// Der Link oeffnet chess.com; dabei liegt die Partie in der Zwischenablage zum Einfuegen.
for (const a of document.querySelectorAll(".pgn-com")) {
  a.addEventListener("click", () => {
    const pgn = pgnText();
    const fail = () => window.prompt("Diese Partie kopieren und auf chess.com einfügen:", pgn);
    if (!navigator.clipboard) { fail(); return; }
    navigator.clipboard.writeText(pgn).then(() => { a.textContent = "Kopiert, dort einfügen"; }, fail);
  });
}
