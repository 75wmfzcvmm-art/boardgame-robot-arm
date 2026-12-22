// Arm-Fernsteuerung – Oberflaeche. Zustand kommt vom Laptop (state, 10 Hz), Befehle gehen per cmd().
import { Conn, PROTOCOL } from "./conn.js";
import { Board, parseFen, pieceName } from "./board.js";

const APP_VERSION = "0.2.0";
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const JOINT_DE = { base: "Basis", shoulder: "Schulter", elbow: "Ellbogen", forearm_roll: "Unterarm",
                   wrist_pitch: "Nicken", wrist_roll: "Rollen", gripper: "Greifer" };
const JOINTS = ["base", "shoulder", "elbow", "forearm_roll", "wrist_pitch", "wrist_roll"];

const store = {
  get: (k, d = "") => { try { return localStorage.getItem("arm." + k) ?? d; } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem("arm." + k, v); } catch { /* privat */ } },
};

const conn = new Conn();
let state = null;
let welcome = null;
let step = 10;
let sel = null, sel2 = null, promo = "q";
let localServer = null;     // App kommt direkt vom Laptop
let wakeLock = null;
let lastFrameAt = 0;

// ================================================================== Kennung dieses Geraets
function randomKey() {
  const a = new Uint8Array(12);
  crypto.getRandomValues(a);           // geht auch ohne HTTPS (randomUUID nicht)
  return [...a].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const myKey = store.get("key") || (() => { const k = randomKey(); store.set("key", k); return k; })();

// ================================================================== Hinweise / Dialog
let lastToast = { text: "", t: 0 };
let lastStopAt = 0;
function toast(text, level = "info", ms = 3800) {
  const now = performance.now();
  if (text === lastToast.text && now - lastToast.t < 2000) return;     // keine Doppelmeldung
  lastToast = { text, t: now };
  const el = document.createElement("div");
  el.className = "toast " + level;
  el.textContent = text;
  $("#toasts").prepend(el);
  while ($("#toasts").children.length > 2) $("#toasts").lastChild.remove();
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 300); }, ms);
}

function confirmDlg(title, text, { ok = "OK", destructive = false } = {}) {
  const dlg = $("#confirm");
  $("#cfTitle").textContent = title;
  $("#cfText").textContent = text;
  $("#cfOk").textContent = ok;
  $("#cfOk").classList.toggle("destructive", destructive);
  dlg.returnValue = "";
  dlg.showModal();
  return new Promise((res) => dlg.addEventListener("close", () => res(dlg.returnValue === "ok"), { once: true }));
}

async function run(name, args = {}, okText) {
  try {
    const r = await conn.cmd(name, args);
    if (okText) toast(okText, "ok", 2200);
    return r;
  } catch (e) {
    // Abbruch durch Stopp oder Stoerfall: das sagt schon die Stopp-Meldung bzw. der Stoerfall-Kasten
    const byStop = performance.now() - lastStopAt < 4000 && /angehalten|nicht gestartet/.test(e.message);
    if (!byStop) toast(e.message, "error", 5000);
    return null;
  }
}

// ================================================================== Verbindung einrichten
function normalizeUrl(u) {
  u = (u || "").trim();
  if (!u) return "";
  if (/^https?:\/\//i.test(u)) u = u.replace(/^http/i, "ws");
  if (!/^wss?:\/\//i.test(u)) u = (location.protocol === "https:" ? "wss://" : "ws://") + u;
  const url = new URL(u);
  if (url.pathname === "/" || url.pathname === "") url.pathname = "/ws";
  return url.toString();
}

function readHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  if (h.get("token")) store.set("token", h.get("token"));
  if (h.get("server")) store.set("server", h.get("server"));
  if (location.hash) history.replaceState(null, "", location.pathname + location.search);   // Token aus der Adresszeile
}

async function detectLocalServer() {
  if (!/^https?:$/.test(location.protocol)) return null;
  try {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 1500);
    const r = await fetch("api/info", { signal: ctl.signal, cache: "no-store" });
    clearTimeout(t);
    if (!r.ok) return null;
    const info = await r.json();
    return info && info.protocol ? info : null;
  } catch { return null; }
}

function serverUrl() {
  const saved = store.get("server");
  if (saved) return normalizeUrl(saved);
  if (localServer) return `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`;
  return "";
}

function mixedContentProblem(url) {
  if (location.protocol !== "https:" || !url.startsWith("ws://")) return false;
  const host = new URL(url).hostname;
  return !(host === "localhost" || host === "127.0.0.1");
}

function doConnect() {
  const url = serverUrl();
  const token = store.get("token");
  if (!url || !token) {
    selectTab("setup");
    setupNote(!url ? "Serveradresse fehlt." : "Token fehlt – es steht im Terminal des Laptops.");
    return;
  }
  if (mixedContentProblem(url)) {
    setupNote("Diese Seite läuft über HTTPS, deshalb blockiert der Browser ws://. Entweder die App direkt vom Laptop öffnen (Link im Terminal) oder wss:// verwenden, z. B. über Tailscale.");
    selectTab("setup");
    return;
  }
  setupNote("");
  conn.connect({ url, token, key: myKey, name: store.get("name") || defaultName() });
}

function defaultName() {
  const ua = navigator.userAgent;
  if (/iPhone/.test(ua)) return "iPhone";
  if (/iPad/.test(ua)) return "iPad";
  if (/Android/.test(ua)) return "Android";
  if (/Mac/.test(ua)) return "Mac";
  if (/Windows/.test(ua)) return "Windows-PC";
  return "Browser";
}

function setupNote(t) { $("#setupNote").textContent = t; }

function fillSetup() {
  $("#srvUrl").value = store.get("server") || (localServer ? `(dieser Laptop) ${location.host}` : "");
  $("#srvToken").value = store.get("token");
  $("#devName").value = store.get("name");
  $("#devName").placeholder = defaultName();
}

$("#setupForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const raw = $("#srvUrl").value.trim();
  if (raw.startsWith("(dieser Laptop)") || (!raw && localServer)) store.set("server", "");
  else {
    try { store.set("server", normalizeUrl(raw)); } catch { setupNote("Adresse ungültig"); return; }
  }
  store.set("token", $("#srvToken").value.trim());
  store.set("name", $("#devName").value.trim());
  fillSetup();
  doConnect();
});
$("#disconnectBtn").addEventListener("click", () => conn.disconnect());
$("#connInfo").addEventListener("click", () => selectTab("setup"));

// ================================================================== Verbindungsstatus
conn.addEventListener("status", (e) => {
  const { status, detail } = e.detail;
  const dot = $("#dot");
  dot.className = "dot " + ({ open: "ok", connecting: "wait", error: "err" }[status] || "");
  if (status !== "open") {
    $("#srvName").textContent = status === "connecting" ? "Verbinde …" : status === "error" ? "Keine Verbindung" : "Nicht verbunden";
    $("#connSub").textContent = detail || (status === "idle" ? "Verbindung einrichten" : "");
    if (status === "error") { toast(detail || "Verbindung fehlgeschlagen", "error"); selectTab("setup"); setupNote(detail || ""); }
    state = null;
    render();
  }
});

conn.addEventListener("welcome", (e) => {
  welcome = e.detail;
  $("#srvName").textContent = welcome.name;
  if (welcome.protocol !== PROTOCOL) toast(`Server spricht Protokoll ${welcome.protocol}, App ${PROTOCOL} – bitte beides aktualisieren`, "warn", 8000);
  $("#log").innerHTML = "";
  for (const ev of welcome.log || []) addLog(ev, false);
  $("#versionText").textContent = `App ${APP_VERSION} · Server ${welcome.version} · Protokoll ${PROTOCOL}`;
  updateVideoSubscription();
});

conn.addEventListener("state", (e) => { state = e.detail; render(); });
conn.addEventListener("event", (e) => addLog(e.detail, true));
conn.addEventListener("latency", (e) => {
  const el = $("#lat");
  el.hidden = false;
  el.textContent = `${Math.round(e.detail)} ms`;
});
conn.addEventListener("servererror", (e) => toast(e.detail.text || "Serverfehler", "error"));

function addLog(ev, live) {
  const li = document.createElement("li");
  const t = new Date(ev.ts * 1000);
  li.innerHTML = `<time>${t.toLocaleTimeString("de-DE")}</time><span class="${ev.level}"></span>`;
  li.lastChild.textContent = ev.text;
  $("#log").prepend(li);
  while ($("#log").children.length > 150) $("#log").lastChild.remove();
  if (/STOPP|Stopp/.test(ev.text)) lastStopAt = performance.now();
  const shownInFault = ev.level === "error" && /unterbrochen/.test(ev.text);   // steht im Stoerfall-Kasten
  if (live && !shownInFault && (ev.level === "warn" || ev.level === "error")) toast(ev.text, ev.level);
}

// ================================================================== Video
let frames = 0, fpsT0 = performance.now(), currentUrl = null;
conn.addEventListener("frame", (e) => {
  const url = URL.createObjectURL(e.detail);
  const img = $("#video");
  img.onload = () => { if (currentUrl && currentUrl !== url) URL.revokeObjectURL(currentUrl); currentUrl = url; };
  img.src = url;
  lastFrameAt = performance.now();
  frames++;
  $("#videoOff").hidden = true;
});
setInterval(() => {
  const now = performance.now();
  $("#fps").textContent = `${(frames * 1000 / (now - fpsT0)).toFixed(0)} fps`;
  frames = 0; fpsT0 = now;
  if (now - lastFrameAt > 3000) $("#videoOff").hidden = false;
}, 1000);

function updateVideoSubscription() {
  if (conn.status === "open") conn.video($("#videoOn").checked && !document.hidden);
}
$("#videoOn").addEventListener("change", () => { store.set("video", $("#videoOn").checked ? "1" : "0"); updateVideoSubscription(); });

$("#crossBtn").addEventListener("click", () => {
  const on = $("#cross").hidden;
  $("#cross").hidden = !on;
  $("#crossBtn").setAttribute("aria-pressed", String(on));
});
$("#snapBtn").addEventListener("click", async () => {
  if (await run("snapshot")) toast("Foto wird gespeichert", "ok", 1800);
});
conn.addEventListener("snapshot", async (e) => {
  const name = `arm-${new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19)}.jpg`;
  const file = new File([e.detail], name, { type: "image/jpeg" });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "Kamerabild Arm" }); return; } catch { /* abgebrochen */ }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(file);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});
const wrap = $("#videoWrap");
if (!(wrap.requestFullscreen || wrap.webkitRequestFullscreen)) $("#fsBtn").hidden = true;
$("#fsBtn").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else (wrap.requestFullscreen || wrap.webkitRequestFullscreen).call(wrap);
});

// ================================================================== Steuer-Leihe, Stopp
const isCtl = () => !!(state && state.controller && state.controller.key === myKey);

$("#ctlBtn").addEventListener("click", async () => {
  if (!state) return;
  if (isCtl()) { await run("control", { take: false }); return; }
  if (state.controller) {
    const ok = await confirmDlg("Steuerung übernehmen?", `${state.controller.name} steuert gerade. Danach kann nur noch dieses Gerät den Arm bewegen.`, { ok: "Übernehmen" });
    if (ok) await run("control", { take: true, force: true }, "Du steuerst jetzt");
  } else {
    await run("control", { take: true }, "Du steuerst jetzt");
  }
});

async function stop() {
  lastStopAt = performance.now();
  if (navigator.vibrate) navigator.vibrate(60);
  await run("stop");
}
$("#stopBtn").addEventListener("click", stop);

// ================================================================== Arm-Befehle
$$("[data-cmd]").forEach((b) => b.addEventListener("click", () => run(b.dataset.cmd, JSON.parse(b.dataset.args || "{}"))));

$("#torqueSw").addEventListener("change", async (e) => {
  const want = e.target.checked;
  e.target.checked = !want;                      // zeigt erst den echten Zustand vom Server
  if (want) {
    const hw = state && state.mode === "hardware";
    const ok = await confirmDlg("Drehmoment einschalten?",
      (hw ? "Hand am Not-Aus, Umgebung frei. " : "") + "Der Arm fährt danach langsam in die Parkposition.", { ok: "Einschalten" });
    if (ok) await run("enable", {}, "Drehmoment an");
  } else {
    const ok = await confirmDlg("Drehmoment ausschalten?", "Der Arm wird kraftlos und kann absacken. Vorher abstützen.", { ok: "Ausschalten", destructive: true });
    if (ok) await run("disable", {}, "Drehmoment aus");
  }
});

$("#speed").addEventListener("input", (e) => { $("#speedOut").textContent = `${e.target.value} %`; });
$("#speed").addEventListener("change", (e) => run("speed", { value: e.target.value / 100 }));
$("#gripW").addEventListener("input", (e) => { $("#gripOut").textContent = `${e.target.value} mm`; });
$("#gripW").addEventListener("change", (e) => run("grip", { width: +e.target.value }));

function segmented(el, attr, onPick) {
  el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    onPick(b.dataset[attr]);
  }));
}
segmented($("#stepSeg"), "step", (v) => { step = +v; store.set("step", v); });
segmented($("#promoSeg"), "p", (v) => { promo = v; });
{
  const saved = store.get("step", "10");
  $$("#stepSeg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.step === saved)));
  step = +saved;
}

/** Tippen relativ zum Kamerabild: oben = vom Arm weg, links = links im Bild. */
function jogArgs(dir) {
  const yaw = ((state && state.pose && state.pose.joints) ? state.pose.joints[0] : 0) * Math.PI / 180;
  const up = [Math.cos(yaw), Math.sin(yaw)], left = [-Math.sin(yaw), Math.cos(yaw)];
  const r = (v) => Math.round(v * 10) / 10;
  switch (dir) {
    case "up": return { dx: r(step * up[0]), dy: r(step * up[1]) };
    case "down": return { dx: r(-step * up[0]), dy: r(-step * up[1]) };
    case "left": return { dx: r(step * left[0]), dy: r(step * left[1]) };
    case "right": return { dx: r(-step * left[0]), dy: r(-step * left[1]) };
    case "zup": return { dz: step };
    case "zdown": return { dz: -step };
    case "rotl": return { drot: 15 };
    case "rotr": return { drot: -15 };
  }
  return null;
}
$$("[data-jog]").forEach((b) => b.addEventListener("click", () => run("jog", jogArgs(b.dataset.jog))));

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#confirm").open) { e.preventDefault(); stop(); return; }
  if (/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) || $("#confirm").open) return;
  if (activeTab !== "control" || !isCtl() || !state || state.busy || !state.torque) return;
  const dir = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
                PageUp: "zup", PageDown: "zdown" }[e.key];
  if (dir && !(state.fault && dir !== "zup")) { e.preventDefault(); run("jog", jogArgs(dir)); }
});

// Stoerfall
const SAFE_Z = 110;   // mm Greifpunkt: Finger sicher ueber dem hoechsten Koenig
$("#faultFree").addEventListener("click", async () => {
  if (!(await run("grip", { width: 40 }))) return;
  for (let i = 0; i < 6 && state && state.pose.grip && state.pose.grip[2] < SAFE_Z; i++) {
    if (!(await run("jog", { dz: 40 }))) return;
  }
  toast("Arm steht frei – jetzt die Figuren richten", "ok");
});
$("#faultDone").addEventListener("click", async () => {
  if (await confirmDlg("Zug fertig gestellt?", "Die Figuren stehen so, als wäre der Zug ganz ausgeführt.", { ok: "Ja, fertig" }))
    run("resolve", { choice: "done" }, "Figurenstand übernommen");
});
$("#faultUndo").addEventListener("click", async () => {
  if (await confirmDlg("Wie vor dem Zug?", "Alle Figuren stehen wieder wie vor dem abgebrochenen Zug.", { ok: "Ja, zurückgestellt" }))
    run("resolve", { choice: "undo" }, "Zug zurückgenommen");
});

// ================================================================== Schach
const board = new Board($("#board"), onSquare);

function legalFrom(sq) {
  if (!state) return [];
  return [...new Set(state.board.legal.filter((u) => u.startsWith(sq)).map((u) => u.slice(2, 4)))];
}

function onSquare(sq) {
  if (!state) return;
  if (sel && !sel2 && sq !== sel && legalFrom(sel).includes(sq)) sel2 = sq;
  else if (sel === sq && !sel2) sel = null;
  else { sel = sq; sel2 = null; }
  renderChess();
}

$("#clearSel").addEventListener("click", () => { sel = sel2 = null; renderChess(); });
$("#doMove").addEventListener("click", async () => {
  if (!sel || !sel2) return;
  const needsPromo = state.board.legal.includes(sel + sel2 + "q");
  const mv = sel + sel2 + (needsPromo ? promo : "");
  sel = sel2 = null;
  renderChess();
  if (humanTurn()) await confirmHuman(mv);          // Spiel gegen den Roboter: das war der eigene Zug
  else await run("move", { move: mv });
});
$("#doHover").addEventListener("click", () => run("hover", { square: sel2 || sel }));
$("#newGame").addEventListener("click", async () => {
  if (await confirmDlg("Neue Partie?", "Alle Figuren stehen in der Grundstellung, die Reservedamen in der Ablage.", { ok: "Grundstellung" }))
    run("new_game", {}, "Grundstellung gesetzt");
});

$("#replayStart").addEventListener("click", async () => {
  const game = $("#gameSel").value;
  if (!game) return;
  const g = state.games.find((x) => x.file === game);
  const ok = await confirmDlg("Partie nachspielen?",
    `${g ? `${g.white} – ${g.black}, ${g.plies} Halbzüge. ` : ""}Startet aus der Grundstellung.`, { ok: "Starten" });
  if (!ok) return;
  const r = await run("replay", { game, step: $("#stepMode").checked });
  if (r) toast(`Nachspielen beendet nach ${r.ply} Halbzügen`, "ok");
});
$("#replayNextBtn").addEventListener("click", () => run("replay_next"));
$("#replayPauseBtn").addEventListener("click", () => run("replay_pause", { on: !(state.replay && state.replay.step) }));

// ================================================================== Spiel gegen den Roboter
const playCfg = () => (state && state.vision ? state.vision.play : null);
const humanTurn = () => !!(playCfg() && !state.vision.robot_to_move && !state.board.over);
let robotColor = store.get("robot", "b");
let guessDismissed = null;
segmented($("#robotSeg"), "c", (v) => { robotColor = v; store.set("robot", v); });
$$("#robotSeg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.c === robotColor)));
$("#level").value = store.get("level", "5");
$("#levelOut").textContent = $("#level").value;
$("#level").addEventListener("input", (e) => { $("#levelOut").textContent = e.target.value; store.set("level", e.target.value); });

$("#playStart").addEventListener("click", async () => {
  const white = robotColor === "w";
  const ok = await confirmDlg("Partie gegen den Roboter?",
    "Figuren in Grundstellung aufstellen, Reservedamen in die Ablage. " +
    (white ? "Der Roboter hat Weiß und zieht gleich." : "Der Arm scannt jetzt das Brett, danach ziehen Sie mit Weiß."),
    { ok: "Starten" });
  if (!ok) return;
  if (state.board.history.length && !(await run("new_game"))) return;
  if (!(await run("play", { robot: robotColor, level: +$("#level").value }))) return;
  if (white) { const r = await run("robot_move"); if (r) toast(`Roboter: ${r.san}`, "ok"); }
  else await run("reference", {}, "Brett gemerkt – Sie sind am Zug");
});
$("#detectBtn").addEventListener("click", async () => {
  guessDismissed = null;
  await run("detect");
});
$("#robotBtn").addEventListener("click", async () => { const r = await run("robot_move"); if (r) toast(`Roboter: ${r.san}`, "ok"); });
$("#refBtn").addEventListener("click", () => run("reference", {}, "Brett gemerkt"));
$("#playStop").addEventListener("click", () => run("play", { robot: "off" }));
$("#simHuman").addEventListener("click", () => {
  const legal = state.board.legal;
  const mv = legal[Math.floor(Math.random() * legal.length)];
  run("sim", { human_move: mv });
});
$("#simMiss").addEventListener("click", () => run("sim", { miss_grip: true }, "Nächster Griff geht daneben"));

async function confirmHuman(mv) {
  const r = await run("human_move", { move: mv, reply: !!playCfg() });
  if (!r) return;
  if (r.notes && r.notes.length) toast(r.notes.join(" · "), "warn", 7000);
  if (r.reply) toast(r.reply.result ? `Roboter: ${r.reply.san} – ${r.reply.result}` : `Roboter: ${r.reply.san}`, "ok", 4000);
}
$("#guessOk").addEventListener("click", () => {
  const g = state.vision.guess;
  if (g && g.move) confirmHuman(g.move);
});
$("#guessFix").addEventListener("click", () => {
  guessDismissed = state.vision.guess ? state.vision.guess.ts : null;
  sel = sel2 = null;
  toast("Ihren Zug auf dem Brett antippen: erst die Figur, dann das Zielfeld", "info", 5000);
  render();
});

let viewUrl = null;
conn.addEventListener("boardview", (e) => {
  const url = URL.createObjectURL(e.detail);
  const img = $("#boardView");
  img.onload = () => { if (viewUrl && viewUrl !== url) URL.revokeObjectURL(viewUrl); viewUrl = url; };
  img.src = url;
  $("#viewBlock").hidden = false;
});

function renderPlay(s) {
  const v = s.vision || {};
  const p = v.play;
  $("#playIdle").hidden = !!p;
  $("#playRun").hidden = !p;
  $("#simRow").hidden = s.mode !== "sim";
  const refOk = !!(v.ref && v.ref.current);
  if (p) {
    const over = s.board.over;
    $("#playTitle").textContent = over ? `Partie vorbei: ${s.board.result}` : v.robot_to_move ? "Roboter ist am Zug" : "Sie sind am Zug";
    $("#playEngine").textContent = `Stufe ${p.level}${v.engine ? " · " + v.engine : ""}`;
    $("#playHint").textContent = !v.available ? "Am Laptop fehlt die Bildverarbeitung (pip install opencv-python-headless). Züge per Antippen eingeben."
      : over ? "Neue Partie über „Spielmodus beenden“."
      : v.robot_to_move ? "„Roboter zieht“ antippen."
      : !refOk ? "Brett ist nicht gemerkt: erst „Brett neu merken“, solange die Stellung vor Ihrem Zug steht."
      : "Ziehen Sie am Brett, dann „Ich habe gezogen“. Oder den Zug unten antippen.";
    $("#detectBtn").hidden = !!v.robot_to_move || over;
    $("#robotBtn").hidden = !v.robot_to_move || over;
    if (!refOk || !v.available) $("#detectBtn").disabled = true;
  }
  const g = v.guess;
  const show = !!(g && g.fen === s.board.fen && g.ts !== guessDismissed && !s.busy);
  $("#guessSheet").hidden = !show;
  if (show) {
    $("#guessTitle").textContent = g.move ? `Erkannt: ${g.san}` : "Kein Zug erkannt";
    $("#guessConf").textContent = g.move ? `${Math.round(g.confidence * 100)} %` : "";
    const parts = [];
    if (g.changed && g.changed.length) parts.push(`Geänderte Felder: ${g.changed.join(", ")}`);
    if (!g.move && g.reason) parts.push(g.reason);
    if (g.blind && g.blind.length) parts.push(`Nicht im Bild: ${g.blind.join(", ")}`);
    $("#guessText").textContent = parts.join(" · ");
    $("#guessOk").hidden = !g.move;
    $("#guessOk").textContent = p ? "Stimmt – Roboter antwortet" : "Stimmt";
    $("#guessFix").textContent = g.move ? "Anderer Zug" : "Zug antippen";
    const alts = (g.alternatives || []).filter((a) => a.san !== g.san).slice(0, 3);
    $("#guessAlts").innerHTML = "";
    for (const a of alts) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.textContent = a.san;
      b.disabled = !isCtl() || s.busy;
      b.addEventListener("click", () => confirmHuman(a.san));
      $("#guessAlts").append(b);
    }
  }
  $("#viewInfo").textContent = v.ref ? (refOk ? "aktuell" : "veraltet") : "";
}

function renderChess() {
  const b = state ? state.board : null;
  if (!b || !b.fen) return;
  const legalSet = new Set(b.legal);
  if (sel && !sel2 && !Object.keys(board.squares).includes(sel)) sel = null;
  if (sel2 && ![...legalSet].some((u) => u.startsWith(sel + sel2))) sel2 = null;
  const g = state.vision && state.vision.guess;
  const preview = g && g.move && g.fen === b.fen && g.ts !== guessDismissed ? g.move : null;   // erkannter Zug
  const map = board.render({ fen: b.fen, last: preview || b.last, sel: sel2 || sel, targets: sel && !sel2 ? legalFrom(sel) : [],
                             check: b.check });
  $("#turnText").textContent = b.over ? `Partie vorbei: ${b.result}` : `${b.turn === "w" ? "Weiß" : "Schwarz"} am Zug${b.check ? " – Schach" : ""}`;
  $("#chessHint").textContent = b.history.length ? `${b.history.length} Halbzüge` : "Figur antippen";
  const hist = $("#history");
  hist.innerHTML = "";
  for (let i = 0; i < b.history.length; i += 2) {
    const li = document.createElement("li");
    li.innerHTML = `<b>${i / 2 + 1}.</b>`;
    li.append(b.history[i] + (b.history[i + 1] ? " " + b.history[i + 1] : ""));
    hist.append(li);
  }
  const sheet = $("#moveSheet");
  sheet.hidden = !sel;
  if (sel) {
    if (sel2) {
      $("#moveTitle").textContent = `Zug ${sel} → ${sel2}`;
      $("#doMove").hidden = false;
      $("#doMove").textContent = humanTurn() ? "Das war mein Zug" : "Zug ausführen";
      if (humanTurn()) $("#doMove").disabled = !isCtl() || !!state.busy || !!state.fault;
      $("#doHover").textContent = `Nur über ${sel2}`;
      $("#promo").hidden = !legalSet.has(sel + sel2 + "q");
    } else {
      const p = map[sel];
      $("#moveTitle").textContent = `Feld ${sel}${p ? " · " + pieceName(p) : ""}`;
      $("#doMove").hidden = true;
      $("#doHover").textContent = `Über ${sel} fahren`;
      $("#promo").hidden = true;
    }
  }
}

// ================================================================== Bereiche
let activeTab = store.get("tab", "control");
function selectTab(name) {
  activeTab = name;
  store.set("tab", name);
  $$(".tabbar [data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === name)));
  $$(".tab").forEach((t) => { t.hidden = t.id !== "tab-" + name; });
  if (name === "setup") fillSetup();
}
$$(".tabbar [data-tab]").forEach((b) => b.addEventListener("click", () => {
  selectTab(b.dataset.tab);
  if (window.matchMedia("(max-width: 899px)").matches) window.scrollTo({ top: $(".panel").offsetTop - 70, behavior: "smooth" });
}));

// ================================================================== Darstellung
function fmt(v, d = 0) { return v === null || v === undefined ? "–" : Number(v).toFixed(d); }

let lastGames = "";
function render() {
  const open = conn.status === "open" && !!state;
  const ctl = isCtl();
  const s = state || {};
  // Leiste oben
  $("#ctlBtn").disabled = !open;
  $("#ctlBtn").textContent = ctl ? "Du steuerst" : s.controller ? "Übernehmen" : "Steuern";
  $("#ctlBtn").classList.toggle("on", ctl);
  $("#modeBadge").hidden = !open;
  $("#modeBadge").textContent = s.mode === "hardware" ? "ECHTER ARM" : "SIMULATION";
  $("#modeBadge").classList.toggle("hw", s.mode === "hardware");
  if (open) $("#connSub").textContent = ctl ? "Du steuerst" : s.controller ? `Steuert: ${s.controller.name}` : "Zuschauer · niemand steuert";
  $("#stopBtn").disabled = !open;

  // Freigaben
  const ok = { ctl, idle: !s.busy, torque: !!s.torque, notorque: !s.torque, nofault: !s.fault };
  $$("[data-req]").forEach((el) => {
    el.disabled = !open || !el.dataset.req.split(",").every((r) => ok[r]);
  });
  $("#torqueSw").checked = !!s.torque;
  $("#torqueSw").disabled = !open || !ctl || !!s.busy;

  // Wake Lock
  updateWakeLock(open && ctl);
  if (!open) return;

  // Tempo / Greifer
  if (document.activeElement !== $("#speed")) {
    $("#speed").value = Math.round(s.speed * 100);
    $("#speedOut").textContent = `${Math.round(s.speed * 100)} %`;
  }
  const width = s.pose && s.pose.width;
  if (width && document.activeElement !== $("#gripW")) {
    $("#gripW").value = Math.round(width);
    $("#gripOut").textContent = `${fmt(width)} mm`;
  }

  // Fahrt
  const job = s.job;
  $("#jobBar").hidden = !job;
  if (job) {
    $("#jobName").textContent = job.name;
    $("#jobStep").textContent = job.step;
    $("#jobEta").textContent = job.eta != null ? `noch ${Math.ceil(job.eta)} s` : "";
    $("#jobFill").style.width = `${Math.round(job.progress * 100)}%`;
  }
  $("#faultBox").hidden = !s.fault;
  if (s.fault) $("#faultText").textContent = s.fault.text;

  // Schach
  renderChess();
  renderPlay(s);
  const gamesKey = JSON.stringify(s.games || []);
  if (gamesKey !== lastGames) {
    lastGames = gamesKey;
    const selEl = $("#gameSel");
    selEl.innerHTML = "";
    for (const g of s.games || []) {
      const o = document.createElement("option");
      o.value = g.file;
      o.textContent = `${g.white.split(",")[0]} – ${g.black.split(",")[0]}${g.date ? " (" + g.date.slice(0, 4) + ")" : ""}`;
      selEl.append(o);
    }
  }
  const rp = s.replay;
  $("#replayIdle").hidden = !!rp;
  $("#replayRun").hidden = !rp;
  if (rp) {
    $("#replayTitle").textContent = rp.title;
    $("#replayCount").textContent = `${rp.ply} / ${rp.total}`;
    $("#replayFill").style.width = `${Math.round((rp.ply / rp.total) * 100)}%`;
    $("#replayNext").textContent = rp.waiting ? `Wartet · nächster Halbzug ${rp.next}` : `Fährt · ${rp.next || ""}`;
    $("#replayNextBtn").disabled = !ctl || !rp.waiting;
    $("#replayPauseBtn").textContent = rp.step ? "Am Stück weiter" : "Pause";
  }

  // Status
  const g = s.pose && s.pose.grip;
  $("#px").textContent = g ? fmt(g[0]) : "–";
  $("#py").textContent = g ? fmt(g[1]) : "–";
  $("#pz").textContent = g ? fmt(g[2]) : "–";
  const jl = $("#jointList");
  if (s.pose && s.pose.joints) {
    jl.innerHTML = JOINTS.map((j, i) => `<div class="cell"><span>${JOINT_DE[j]}</span><span class="secondary num">${fmt(s.pose.joints[i], 1)}°</span></div>`).join("")
      + `<div class="cell"><span>Greiferöffnung</span><span class="secondary num">${fmt(s.pose.width, 1)} mm</span></div>`;
  }
  $("#powerList").innerHTML = (s.power || []).map((r) => {
    const frac = r.limit ? r.current / r.limit : 0;
    const cls = frac >= 0.9 ? "bad" : frac >= 0.7 ? "warn" : "";
    const src = r.source.replace(/\s*\(.*\)$/, "");
    return `<div class="cell col rail"><div class="cell-line"><span class="headline">${r.name}-Schiene</span>`
      + `<span class="num ${r.low ? "bad-text" : ""}">${fmt(r.volt, 1)} V</span></div>`
      + `<div class="progress"><div class="progress-fill ${cls}" style="width:${Math.min(100, Math.round(frac * 100))}%"></div></div>`
      + `<div class="cell-line secondary"><span>${src}${r.low ? " · Spannung zu niedrig" : ""}</span><span class="num">${fmt(r.current, 2)} / ${fmt(r.limit, 1)} A</span></div></div>`;
  }).join("") || `<div class="cell secondary">Noch keine Messwerte</div>`;
  const gr = s.grip;
  if (gr && !gr.skipped) {
    $("#gripText").innerHTML = "";
    const st = document.createElement("span");
    st.className = gr.ok ? "ok-text" : "bad-text";
    st.textContent = gr.ok ? "Gegriffen" : "Daneben";
    $("#gripText").append(st, ` · ${gr.piece || ""}`);
    $("#gripVal").textContent = `${fmt(gr.width, 1)} mm (Figur ${fmt(gr.expected)}) · Last ${fmt(gr.load)} %`;
  }
  $("#servoTbl tbody").innerHTML = (s.servos || []).map((sv) => {
    const nom = sv.model === "sts3032" ? 5 : sv.model ? 12 : (sv.id <= 6 ? 12 : 5);
    const tc = sv.temp == null ? "" : sv.temp >= 65 ? "bad" : sv.temp >= 55 ? "warn" : "";
    const vc = sv.volt == null ? "" : sv.volt < nom * 0.88 ? "bad" : sv.volt < nom * 0.94 ? "warn" : "";
    const lc = sv.load == null ? "" : sv.load >= 85 ? "bad" : sv.load >= 60 ? "warn" : "";
    const err = (sv.err || []).length ? `<span class="err-tag">${sv.err.join(", ")}</span>` : "";
    return `<tr><td class="num">${sv.id}</td><td>${JOINT_DE[sv.joint] || sv.joint}${err}</td>`
      + `<td class="num ${tc}">${fmt(sv.temp)}</td><td class="num ${vc}">${fmt(sv.volt, 1)}</td><td class="num">${fmt(sv.amps, 2)}</td><td class="num ${lc}">${fmt(sv.load)}</td></tr>`;
  }).join("");
  $("#busChip").textContent = s.bus_ok ? "Bus antwortet" : "Bus antwortet nicht";
  $("#busChip").style.color = s.bus_ok ? "var(--green)" : "var(--red)";
  $("#clientsText").textContent = `${(s.clients || []).length} Gerät${(s.clients || []).length === 1 ? "" : "e"} verbunden`;
}

async function updateWakeLock(want) {
  want = want && $("#wakeOn").checked && !document.hidden && "wakeLock" in navigator;
  if (want && !wakeLock) {
    try {
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", () => { wakeLock = null; });
    } catch { wakeLock = null; }
  } else if (!want && wakeLock) {
    wakeLock.release().catch(() => {});
    wakeLock = null;
  }
}
$("#wakeOn").addEventListener("change", () => { store.set("wake", $("#wakeOn").checked ? "1" : "0"); render(); });
document.addEventListener("visibilitychange", () => { updateVideoSubscription(); render(); });

// ================================================================== Start
(async function start() {
  $("#videoOn").checked = store.get("video", "1") === "1";
  $("#wakeOn").checked = store.get("wake", "1") === "1";
  $("#versionText").textContent = `App ${APP_VERSION} · Protokoll ${PROTOCOL}`;
  readHash();
  selectTab(activeTab);
  render();
  localServer = await detectLocalServer();
  fillSetup();
  if (serverUrl() && store.get("token")) doConnect();
  else selectTab("setup");
  if ("serviceWorker" in navigator && window.isSecureContext && !/^(localhost|127\.)/.test(location.hostname)) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
})();
