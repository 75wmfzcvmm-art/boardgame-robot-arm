// Ende-zu-Ende: mac_kamera.py (nachgestellte Kamera) -> live.html?quelle=mac erkennt Zuege.
//   FRAMES=<Bilder wie bei live.cjs> PYTHON=<python mit opencv> node tests/mac.cjs
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");
const http = require("http");

const F = process.env.FRAMES, PORT = 8799;
const meta = JSON.parse(fs.readFileSync(path.join(F, "meta.json")));
const show = (n) => fs.writeFileSync(path.join(F, "current.txt"), n);
const get = (p, headers = {}) => new Promise((ok) => http.get({ host: "127.0.0.1", port: PORT, path: p, headers }, (r) => { r.resume(); ok(r.statusCode); }).on("error", () => ok(0)));

(async () => {
  show("p0");
  const py = spawn(process.env.PYTHON || "python3", [path.join(__dirname, "fake_camera.py"), "--port", String(PORT), "--no-browser"],
    { env: { ...process.env, FRAMES: F }, stdio: "inherit" });
  let failed = 0;
  let browser;
  try {
    for (let i = 0; i < 50 && (await get("/frame.jpg")) !== 200; i++) await new Promise((r) => setTimeout(r, 200));
    browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1100, height: 900 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.addInitScript((c) => localStorage.setItem("arm.live.corners", JSON.stringify(c)), meta.corners);
    const check = async (name, fn) => {
      try { await fn(); console.log("ok  ", name); }
      catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0], "| Status:", await page.textContent("#status")); }
    };
    const statusHas = (t) => page.waitForFunction((s) => document.querySelector("#status").textContent.includes(s), t, { timeout: 12000 });
    await page.goto(`http://127.0.0.1:${PORT}/live.html?quelle=mac`);
    await check("Bild vom Mac-Programm, ohne Browser-Kamera", async () => { await page.waitForSelector(".handle", { timeout: 8000 }); });
    await check("fremder Host bekommt kein Bild", async () => {
      const s = await get("/frame.jpg", { Host: "example.com" });
      if (s !== 403) throw new Error("Status " + s);
    });
    if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "mac-setup.png") });
    await check("Start", async () => { await page.click("#startBtn"); await statusHas("Bereit"); });
    for (let i = 1; i <= 4; i++) {
      await check(`erkannt: ${meta.moves[i - 1]}`, async () => {
        show("hand");
        await statusHas("Bewegung");
        show("p" + i);
        await statusHas(`Erkannt: ${meta.moves[i - 1].replace(/^Q/, "D").replace(/^N/, "S")} `);
      });
    }
    await check("breit: Kamerabild links, Bedienung rechts, Felder quadratisch", async () => {
      const v = await page.locator("#view").boundingBox(), g = await page.locator("#game").boundingBox();
      if (!(v.width > 600 && g.x > v.x + v.width && Math.abs(g.y - v.y) < 30)) throw new Error(JSON.stringify([v, g]));
      const s = await page.locator('#board [data-sq="a4"]').boundingBox();
      if (Math.abs(s.width - s.height) > 1) throw new Error("Feld " + s.width + "x" + s.height);
    });
    await check("Live-Analyse am Mac: Pfeil im grossen Kamerabild", async () => {
      await page.click("#topOn");
      await page.waitForFunction(() => document.querySelectorAll("#overlay .best-line").length === 3, null, { timeout: 40000 });
      if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, "mac.png") });
    });
    await check("Analyse und Partie speichern auch am Mac", async () => {
      const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#saveRow .pgn-save")]);
      if (!fs.readFileSync(await dl.path(), "utf8").includes("1. e4 d5")) throw new Error("PGN");
      await page.click("#analyseBtn");
      await page.waitForSelector("#revBody:not([hidden])", { timeout: 90000 });
      await page.click("#backBtn");
      await page.waitForSelector("#game:not([hidden])");
    });
    await check("Kamera weg wird gemeldet und erholt sich", async () => {
      show("weg");
      await statusHas("Kein Bild");
      show("p4");
      await statusHas("Bereit");
    });
    if (errors.length) { failed++; console.log("FAIL Browserfehler:", errors.join(" | ")); }
  } finally {
    if (browser) await browser.close();
    py.kill("SIGINT");
  }
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
