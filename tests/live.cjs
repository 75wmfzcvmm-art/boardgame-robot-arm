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
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".png": "image/png" };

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
  for (let i = 1; i <= meta.moves.length; i++) {
    const san = meta.moves[i - 1];
    await check(`live erkannt: ${san}`, async () => {
      await page.evaluate(() => window.__show("hand"));
      await statusHas("Bewegung");
      await page.waitForTimeout(500);
      await page.evaluate((n) => window.__show("p" + n), i);
      await statusHas(`Erkannt: ${san} `);
    });
  }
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
    await page.click('[data-sq="e8"]');
    await page.click('[data-sq="c8"]');
    await statusHas("Erkannt: O-O-O");
  });
  if (errors.length) { failed++; console.log("FAIL Browserfehler:", errors.join(" | ")); }
  await browser.close();
  server.close();
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
