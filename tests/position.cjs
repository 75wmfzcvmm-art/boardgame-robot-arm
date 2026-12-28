// Aus beliebiger Stellung starten: antippen, FEN, Pruefungen, Zuege erkennen, PGN, Analyse.
//   FRAMES=<wie live.cjs>  node tests/position.cjs
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");
const http = require("http");

const ROOT = path.join(__dirname, "..");
const F = process.env.FRAMES;
const meta = JSON.parse(fs.readFileSync(path.join(F, "meta.json")));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".jpg": "image/jpeg", ".wasm": "application/wasm", ".json": "application/json" };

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
  const browser = await chromium.launch();
  const context = await browser.newContext({ ...devices["iPhone 13"] });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript((corners) => {
    localStorage.setItem("arm.live.corners", JSON.stringify(corners));
    const c = document.createElement("canvas");
    c.width = 1920; c.height = 1080;
    const x = c.getContext("2d");
    let img = null;
    window.__show = async (name) => { const i = new Image(); i.src = `/frames/${name}.jpg`; await i.decode(); img = i; };
    setInterval(() => {
      if (img) x.drawImage(img, 0, 0);
      x.fillStyle = `rgba(128,128,128,${0.004 + 0.006 * Math.random()})`;
      x.fillRect(0, 0, c.width, c.height);
    }, 60);
    navigator.mediaDevices.getUserMedia = async () => { await window.__show("p5"); return c.captureStream(15); };
  }, meta.corners);
  let failed = 0;
  const check = async (name, fn) => {
    try { await fn(); console.log("ok  ", name); }
    catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0], "| Status:", await page.textContent("#status")); }
  };
  const statusHas = (t) => page.waitForFunction((s) => document.querySelector("#status").textContent.includes(s), t, { timeout: 12000 });
  const error = () => page.textContent("#editError");
  const pick = async (piece, sq) => { await page.click(`#palette [data-piece="${piece}"]`); await page.click(`#editBoard [data-sq="${sq}"]`); };

  await page.goto(`http://127.0.0.1:${server.address().port}/live.html`);
  await page.click("#camBtn");
  await page.waitForSelector(".handle");
  await page.click("#ownPos");

  await check("Stellung antippen, ungültige Stellungen werden abgelehnt", async () => {
    await page.click("#editClear");
    if (!(await error()).includes("Weiß braucht genau einen König")) throw new Error(await error());
    await page.click("#startBtn");
    if (await page.locator("#game").isVisible()) throw new Error("trotzdem gestartet");
    await pick("K", "e1");
    await pick("k", "e8");
    if (await error()) throw new Error(await error());
    await pick("R", "e4");                          // Schwarz im Schach, aber Weiss am Zug
    if (!(await error()).includes("schwarze König steht im Schach")) throw new Error(await error());
    await page.selectOption("#turnSel", "b");
    if (await error()) throw new Error(await error());
    await pick("P", "a8");
    if (!(await error()).includes("Bauern")) throw new Error(await error());
    await page.click('#editBoard [data-sq="a8"]');  // nochmal antippen: weg
    if (await error()) throw new Error(await error());
  });
  if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "editor.png"), fullPage: true });

  const fen = await page.evaluate(async (moves) => {
    const { Chess } = await import("./js/vendor/chess.js");
    const g = new Chess();
    for (const m of moves.slice(0, 5)) g.move(m);
    return g.fen();
  }, meta.moves);
  await check("FEN einfügen und ab dort erkennen (Schwarz beginnt, mit Rochade)", async () => {
    await page.fill("#fenIn", fen);
    await page.press("#fenIn", "Enter");
    if ((await page.inputValue("#turnSel")) !== "b") throw new Error("Seite am Zug");
    await page.click("#startBtn");
    await statusHas("Bereit");
    for (let i = 6; i <= 9; i++) {
      await page.evaluate(() => window.__show("hand"));
      await statusHas("Bewegung");
      await page.evaluate((n) => window.__show("p" + n), i);
      await statusHas(`Erkannt: ${meta.moves[i - 1].replace(/^N/, "S").replace(/^B/, "L")} `);
    }
    const h = await page.locator("#history li").allTextContents();
    if (h.join(" | ") !== "3…Sc6 | 4.Le2 Lg4 | 5.O-O") throw new Error(h.join(" | "));
  });
  await check("PGN nennt die Startstellung", async () => {
    const [dl] = await Promise.all([page.waitForEvent("download"), page.evaluate(() => {
      window.matchMedia = () => ({ matches: false }); document.querySelector("#saveRow .pgn-save").click();
    })]);
    const pgn = fs.readFileSync(await dl.path(), "utf8");
    if (!pgn.includes('[SetUp "1"]') || !pgn.includes(`[FEN "${fen}"]`) || !pgn.includes("3. ... Nc6 4. Be2 Bg4 5. O-O")) throw new Error(pgn);
  });
  await check("Analyse ab eigener Stellung, auch nach dem Neuladen", async () => {
    await page.click("#analyseBtn");
    await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
    await page.click("#revFirst");
    await page.click("#revNext");
    if (!(await page.textContent("#revInfo")).startsWith("3… Sc6")) throw new Error(await page.textContent("#revInfo"));
    await page.reload();
    await page.click("#lastBtn");
    await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
    if ((await page.locator("#revList button").count()) !== 4) throw new Error("Zugliste");
  });
  if (errors.length) { failed++; console.log("FAIL Browserfehler:", errors.join(" | ")); }
  await browser.close();
  server.close();
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
