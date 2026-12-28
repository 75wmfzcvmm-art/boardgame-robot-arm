// Live-Zugerkennung mit der Handykamera. Alles laeuft auf dem Geraet, es wird nichts gesendet.
import { Chess } from "./vendor/chess.js";
import { Board } from "./board.js";
import { homography, sample, squareChange, guessMove, affected } from "./vision.js";

const $ = (s) => document.querySelector(s);
const TICK_MS = 250;
const MOVING = 5;            // Aenderung eines Feldes zwischen zwei Bildern: Bewegung im Bild
const STILL_TICKS = 4;       // so lange muss das Bild ruhig sein
const SAME = 3;              // darunter gilt das Brett als unveraendert (Referenz nachfuehren)
const TOO_MANY = 12;         // mehr geaenderte Felder: Hand im Bild oder Handy verschoben
const SURE = 0.15;           // Mindestsicherheit, um einen Zug von selbst zu uebernehmen

const video = $("#cam"), svg = $("#overlay"), macView = $("#camMac");
// "?quelle=mac": die Bilder kommen von mac_kamera.py (z. B. iPhone als Kamera 0), nicht vom Browser
const MAC = new URLSearchParams(location.search).get("quelle") === "mac";
const source = MAC ? macView : video;
const srcW = () => (MAC ? macView.width : video.videoWidth);
const srcH = () => (MAC ? macView.height : video.videoHeight);
let macOk = false;
const work = document.createElement("canvas");
const ctx = work.getContext("2d", { willReadFrequently: true });
const chess = new Chess();

let corners = loadCorners();         // a1, h1, h8, a8 als Anteil von Breite/Hoehe
let running = false, timer = null;
let ref = null, prev = null, still = 0, pending = null;
let paused = false;                  // nach "Zurueck": nichts von selbst uebernehmen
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
  await listCameras(stream);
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
  setTimeout(macLoop, 150);
}

function showSetup() {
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
if (MAC) startCamera();

async function wake() {
  try { if ("wakeLock" in navigator && !document.hidden) await navigator.wakeLock.request("screen"); } catch { /* egal */ }
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && video.srcObject) { wake(); video.play().catch(() => {}); still = 0; prev = null; }
});

function frame() {
  const W = srcW(), H = srcH();
  if (!W || (MAC && !macOk)) return null;
  const s = Math.min(1, 960 / Math.max(W, H));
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
  if (running) return;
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
  ref = f; prev = null; still = 0; pending = null; paused = false; marked = [];
  running = true;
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
  status("Ecken ausrichten, dann wieder „Los geht’s“. Die Partie beginnt neu.");
  chess.reset();
});

function tick() {
  if (paused) return;
  const cur = frame();
  if (!cur) return;
  const moving = !prev || Math.max(...Object.values(squareChange(prev, cur))) > MOVING;
  prev = cur;
  if (moving) {
    if (still >= STILL_TICKS || still === 0) status("Bewegung im Bild …");
    still = 0;
    pending = null;
    return;
  }
  if (++still < STILL_TICKS) return;
  const change = squareChange(ref, cur);
  if (Math.max(...Object.values(change)) < SAME) {
    ref = cur;                                   // unveraendert: Licht nachfuehren
    pending = null;
    status(chess.isGameOver() ? "Partie beendet." : "Bereit. Mach deinen Zug.", "ok");
    return;
  }
  const g = guessMove(chess, change);
  if (g.changed.length > TOO_MANY) {
    status("Zu viel verändert: Hand im Bild oder Handy verschoben?", "bad");
  } else if (g.move && g.confidence >= SURE) {
    const key = g.move.from + g.move.to;
    if (pending === key) apply(g.move, cur, `${Math.round(g.confidence * 100)} % sicher`);
    else pending = key;                          // erst beim zweiten gleichen Ergebnis uebernehmen
    return;
  } else if (g.changed.length) {
    status(g.move ? "Nicht sicher. Tippe deinen Zug unten auf dem Brett an." : "Kein erlaubter Zug erkannt.", "bad");
  } else {
    status("Bereit. Mach deinen Zug.", "ok");
  }
  pending = null;
}

function apply(move, cur, note) {
  const mv = chess.move({ from: move.from, to: move.to, promotion: "q" });
  ref = cur;
  paused = false;
  pending = null;
  sel = null;
  marked = affected(mv);
  drawOverlay();
  renderBoard();
  const end = chess.isCheckmate() ? " · Matt" : chess.isDraw() ? " · Remis" : chess.inCheck() ? " · Schach" : "";
  status(`Erkannt: ${mv.san}${end} (${note})`, "ok");
}

$("#undoBtn").addEventListener("click", () => {
  if (!chess.undo()) return;
  paused = true;                 // sonst wuerde derselbe Zug sofort wieder erkannt
  marked = []; sel = null;
  drawOverlay();
  renderBoard();
  status("Zurückgenommen. Tippe den richtigen Zug an, oder stell die Figur zurück und tippe „Brett merken“.");
});
$("#rememberBtn").addEventListener("click", () => {
  const f = frame();
  if (!f) return;
  ref = f; prev = null; still = 0; pending = null; paused = false; marked = [];
  drawOverlay();
  status("Brett gemerkt.", "ok");
});

function onSquare(sq) {
  if (!running) return;
  const moves = chess.moves({ verbose: true });
  const mv = sel && moves.find((m) => m.from === sel && m.to === sq);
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
  const hist = $("#history");
  hist.textContent = "";
  const h = chess.history();
  for (let i = 0; i < h.length; i += 2) {
    const li = document.createElement("li");
    const n = document.createElement("b");
    n.textContent = `${i / 2 + 1}.`;
    li.append(n, h[i] + (h[i + 1] ? " " + h[i + 1] : ""));
    hist.append(li);
  }
}
