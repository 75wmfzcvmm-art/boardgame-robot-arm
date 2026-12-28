// Test der Live-Erkennung mit einer nachgestellten Kamera.
//   FRAMES=<ordner mit p0.jpg..pN.jpg, hand.jpg, meta.json>  node tests/live.cjs
// Die Bilder erzeugt man aus der Simulation (Grundstellung, dann je Halbzug eines).
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");
const http = require("http");

const ROOT = path.join(__dirname, "..");
const F = process.env.FRAMES;
const meta = JSON.parse(fs.readFileSync(path.join(F, "meta.json")));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".png": "image/png", ".wasm": "application/wasm", ".json": "application/json" };

(async () => {
  const server = http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split("?")[0]);
    const file = u.startsWith("/frames/") ? path.join(F, path.basename(u)) : path.join(ROOT, path.normalize(u));
    fs.readFile(file, (err, data) => {
      if (err) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
      res.end(data);
    });
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.addInitScript((corners) => {
    localStorage.setItem("arm.live.corners", JSON.stringify(corners));
    const c = document.createElement("canvas");
    c.width = 1920; c.height = 1080;
    const x = c.getContext("2d");
    let img = null, tick = 0;
    window.__show = async (name) => { const i = new Image(); i.src = `/frames/${name}.jpg`; await i.decode(); img = i; };
    setInterval(() => {              // laufende "Kamera" mit etwas Bildrauschen
      if (img) x.drawImage(img, 0, 0);
      x.fillStyle = `rgba(128,128,128,${0.004 + 0.006 * Math.random()})`;
      x.fillRect(0, 0, c.width, c.height);
      tick++;
    }, 100);
    window.__opened = [];
    navigator.mediaDevices.getUserMedia = async (o) => {
      window.__opened.push(o.video.deviceId ? o.video.deviceId.exact : "default");
      await window.__show("p0");
      return c.captureStream(10);
    };
    navigator.mediaDevices.enumerateDevices = async () => [
      { kind: "videoinput", deviceId: "mac", label: "FaceTime-HD-Kamera" },
      { kind: "videoinput", deviceId: "phone", label: "iPhone-Kamera" },
    ];
  }, meta.corners);
  let failed = 0;
  const check = async (name, fn) => {
    try { await fn(); console.log("ok  ", name); }
    catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0], "| Status:", await page.textContent("#status")); }
  };
  const de = (san) => san.replace(/^[KQRBN]/, (p) => ({ K: "K", Q: "D", R: "T", B: "L", N: "S" })[p]);
  const times = [];
  const statusHas = (t) => page.waitForFunction((s) => document.querySelector("#status").textContent.includes(s), t, { timeout: 12000 });

  await page.goto(base + "/live.html");
  await check("Kamera startet, vier Ecken", async () => {
    await page.click("#camBtn");
    await page.waitForSelector(".handle");
    if ((await page.locator(".handle").count()) !== 4) throw new Error("keine vier Ecken");
  });
  await check("Kamera wählbar", async () => {
    await page.selectOption("#camSel", "phone");
    await statusHas("Kamera gewechselt");
    if ((await page.evaluate(() => window.__opened.at(-1))) !== "phone") throw new Error("nicht gewechselt");
  });
  await check("Ecke ziehen verschiebt nur diese Ecke", async () => {
    const before = await page.evaluate(() => [...document.querySelectorAll(".handle .dot")].map((d) => d.getAttribute("cx")));
    const b = await page.locator(".handle .grab").first().boundingBox();
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await page.mouse.down();
    await page.mouse.move(b.x + b.width / 2 + 30, b.y + b.height / 2);
    await page.mouse.up();
    const after = await page.evaluate(() => [...document.querySelectorAll(".handle .dot")].map((d) => d.getAttribute("cx")));
    if (before[0] === after[0] || before[1] !== after[1]) throw new Error(before + " / " + after);
    await page.mouse.move(b.x + b.width / 2 + 30, b.y + b.height / 2);
    await page.mouse.down();
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await page.mouse.up();
  });
  if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "live-1.png"), fullPage: true });
  await check("Start: Bereit", async () => { await page.click("#startBtn"); await statusHas("Bereit"); });
  const liveHas = (t) => page.waitForFunction((s) => document.querySelector("#liveInfo").textContent.includes(s), t, { timeout: 40000 });
  await check("Live-Analyse an: Balken und bester Zug schon in der Grundstellung", async () => {
    await page.click("#liveOn");
    await liveHas("Bester Zug jetzt");
    if (!(await page.locator("#liveArrow line").count()) || !(await page.locator("#overlay .best-line").count())) throw new Error("Pfeil fehlt");
  });
  for (let i = 1; i <= meta.moves.length; i++) {
    const san = meta.moves[i - 1];
    await check(`live erkannt: ${san}`, async () => {
      await page.evaluate(() => window.__show("hand"));
      await statusHas("Bewegung");
      const long = i === 8 || i === 10;           // hier sah eine verharrende Hand frueher wie ein Zug aus
      await page.waitForTimeout(long ? 3000 : 500);
      const played = await page.evaluate(() => document.querySelector("#history").textContent);
      if (long && played.includes("Kd8")) throw new Error("Hand als Zug gelesen");
      if ((await page.textContent("#status")).includes("Erkannt") && long) throw new Error("Hand als Zug gelesen");
      await page.evaluate((n) => window.__show("p" + n), i);
      const t0 = Date.now();
      await statusHas(`Erkannt: ${de(san)} `);
      times.push(Date.now() - t0);
      await page.waitForTimeout(700);            // die Meldung bleibt lesbar stehen
      if (!(await page.textContent("#status")).includes(`Erkannt: ${de(san)} `)) throw new Error("Meldung verschwunden");
    });
  }
  console.log(`     Erkennung nach ruhigem Bild: ${Math.min(...times)}-${Math.max(...times)} ms`);
  const square = (id) => page.evaluate((sel) => {
    const s = [...document.querySelectorAll(sel + " .sq")].map((e) => e.getBoundingClientRect());
    return Math.max(...s.map((r) => Math.abs(r.width - r.height)));
  }, id);
  await check("Live-Analyse folgt der Partie, lässt sich abschalten", async () => {
    await liveHas("O-O-O:");
    await liveHas("Bester Zug jetzt");
    console.log("     ", await page.textContent("#liveInfo"), "|", await page.textContent("#liveText"));
    await page.click("#liveOn");
    if (await page.locator("#liveArrow line, #overlay .best-line").count()) throw new Error("Pfeil noch da");
    if (await page.locator("#liveEval").isVisible()) throw new Error("Balken noch da");
    await page.click("#liveOn");
    await liveHas("Bester Zug jetzt");
    if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "liveana.png"), fullPage: true });
  });
  await check("3 beste Züge: drei farbige Pfeile auf Brett und Kamerabild, mit Liste", async () => {
    await page.click("#topOn");
    await page.waitForFunction(() => document.querySelectorAll("#liveTop li").length === 3, null, { timeout: 40000 });
    for (const sel of ["#liveArrow line", "#overlay .best-line"]) {
      const colors = await page.locator(sel).evaluateAll((l) => l.map((e) => getComputedStyle(e).stroke));
      if (colors.length !== 3 || new Set(colors).size !== 3) throw new Error(sel + " " + colors);
    }
    const rows = await page.locator("#liveTop li").allTextContents();
    console.log("     ", rows.join(" | "));
    if (new Set(rows.map((r) => r.slice(1))).size !== 3) throw new Error(rows.join());
    if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "top3.png"), fullPage: true });
    await page.click("#topOn");
    await page.waitForFunction(() => document.querySelectorAll("#liveArrow line").length === 1, null, { timeout: 40000 });
    if (await page.locator("#liveTop").isVisible()) throw new Error("Liste noch da");
  });
  await check("alle 64 Felder quadratisch", async () => {
    const d = await square("#board");
    if (d > 1) throw new Error("Abweichung " + d + " px");
  });
  await check("Partie speichern (PGN) und chess.com mit Zwischenablage", async () => {
    await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
    const [dl] = await Promise.all([page.waitForEvent("download"), page.evaluate(() => {
      window.matchMedia = () => ({ matches: false }); document.querySelector("#saveRow .pgn-save").click();
    })]);
    const pgn = fs.readFileSync(await dl.path(), "utf8");
    if (!dl.suggestedFilename().endsWith(".pgn") || !pgn.includes('[Result "*"]') || !pgn.includes("1. e4 d5 2. exd5")) throw new Error(pgn);
    await page.context().route("https://www.chess.com/**", (r) => r.fulfill({ contentType: "text/html", body: "ok" }));
    const [popup] = await Promise.all([page.context().waitForEvent("page"), page.click("#saveRow .pgn-com")]);
    if (popup.url() !== "https://www.chess.com/analysis") throw new Error(popup.url());
    await popup.close();
    const clip = await page.evaluate(() => navigator.clipboard.readText());
    if (!clip.includes("5. O-O O-O-O *")) throw new Error(clip);
  });
  await check("Trainingsmaterial: je Zug zwei Bilder", async () => {
    const [dl] = await Promise.all([page.waitForEvent("download"), page.evaluate(() => {
      window.matchMedia = () => ({ matches: false }); document.querySelector("#trainBtn").click();
    })]);
    const t = JSON.parse(fs.readFileSync(await dl.path()));
    if (t.samples.length !== meta.moves.length) throw new Error("Anzahl " + t.samples.length);
    if (!t.samples.every((s) => s.before.length > 5000 && s.after.length > 5000 && s.before !== s.after)) throw new Error("Bilder fehlen");
  });
  if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "live-2.png"), fullPage: true });
  await check("ruhige Hand im Bild ist kein Zug", async () => {
    const n = await page.locator("#history li").allTextContents();
    await page.evaluate(() => window.__show("hand"));
    await page.waitForTimeout(3500);
    const m = await page.locator("#history li").allTextContents();
    if (n.join() !== m.join()) throw new Error("Zug trotz Hand: " + m);
  });
  await check("Zurück, dann nichts von selbst; Zug antippen korrigiert", async () => {
    await page.evaluate((n) => window.__show("p" + n), meta.moves.length);
    await page.click("#undoBtn");
    await page.waitForTimeout(2500);
    if ((await page.textContent("#history")).includes("O-O-O")) throw new Error("Zug kam von selbst wieder");
    await page.click('#board [data-sq="e8"]');
    await page.click('#board [data-sq="c8"]');
    await statusHas("Erkannt: O-O-O");
  });
  await check("Analyse: Stockfish, Genauigkeit, Navigation, quadratisch", async () => {
    await page.click("#analyseBtn");
    await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
    const acc = await page.textContent("#accW");
    if (!/^\d+,\d$/.test(acc)) throw new Error("Genauigkeit " + acc);
    if ((await page.locator("#revList button").count()) !== meta.moves.length) throw new Error("Zugliste");
    if ((await square("#revBoard")) > 1) throw new Error("Analysebrett nicht quadratisch");
    await page.click("#revFirst");
    await page.click("#revNext");
    const info = await page.textContent("#revInfo");
    if (!info.startsWith("1. e4: Theorie")) throw new Error(info);
    console.log("     ", await page.textContent("#revOpening"), "| Weiss", acc, "Schwarz", await page.textContent("#accB"));
  });
  if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "review.png"), fullPage: true });
  await check("Analyse: Fehler finden, besten Zug zeigen, nochmal versuchen", async () => {
    await page.click("#errBtn");
    if (await page.locator("#retryBtn").isDisabled()) { console.log("      (keine Fehler in der Testpartie)"); return; }
    await page.click("#bestBtn");
    if (!(await page.locator("#revArrow line").count())) throw new Error("kein Pfeil");
    await page.click("#retryBtn");
    if (!(await page.textContent("#revInfo")).includes("besseren Zug")) throw new Error("kein Uebungsmodus");
  });
  await check("Zurück zur Partie; nach Neuladen: letzte Partie analysierbar", async () => {
    await page.click("#backBtn");
    await page.waitForSelector("#game:not([hidden])");
    await page.reload();
    await page.click("#lastBtn");
    await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
  });
  await check("Patzer: Nächster Fehler, Pfeil, Nochmal mit richtigem Zug", async () => {
    await page.evaluate(() => localStorage.setItem("arm.live.game", JSON.stringify(["e4", "e5", "Qh5", "Nc6", "Bc4", "Nf6", "Qxf7#"])));
    await page.reload();
    await page.click("#lastBtn");
    await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
    await page.click("#revFirst");
    await page.click("#errBtn");
    const info = await page.textContent("#revInfo");
    if (!info.startsWith("3… Sf6: Patzer")) throw new Error(info);
    await page.click("#bestBtn");
    if (!(await page.locator("#revArrow line").count())) throw new Error("kein Pfeil");
    if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "review.png"), fullPage: true });
    await page.click("#retryBtn");
    await page.click('#revBoard [data-sq="g7"]');
    await page.click('#revBoard [data-sq="g6"]');
    await page.waitForFunction(() => document.querySelector("#revInfo").textContent.includes("Gute Lösung"), null, { timeout: 30000 });
  });
  if (errors.length) { failed++; console.log("FAIL Browserfehler:", errors.join(" | ")); }
  await browser.close();
  server.close();
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
