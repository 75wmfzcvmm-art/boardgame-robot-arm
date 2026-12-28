// Rochade in allen Varianten: in einem Zug, in zwei Schritten (Koenig oder Turm zuerst), angetippt.
//   FRAMES=<wie live.cjs, zusaetzlich p9_part0/1.jpg (nur Koenig / nur Turm)> node tests/castle.cjs
const { chromium } = require("playwright");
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
  let failed = 0;

  async function open() {
    const context = await browser.newContext();
    const page = await context.newPage();
    page.errors = [];
    page.on("pageerror", (e) => page.errors.push(e.message));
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
      navigator.mediaDevices.getUserMedia = async () => { await window.__show("p0"); return c.captureStream(15); };
    }, meta.corners);
    await page.goto(`http://127.0.0.1:${server.address().port}/live.html`);
    await page.click("#camBtn");
    await page.waitForSelector(".handle");
    await page.click("#startBtn");
    return page;
  }
  const history = (page) => page.evaluate(() => [...document.querySelectorAll("#history li")].map((li) => li.textContent).join(" "));
  async function until(page, text) {
    await page.waitForFunction((t) => [...document.querySelectorAll("#history li")].map((li) => li.textContent.replace(/^\d+\./, "")).join(" ").includes(t), text, { timeout: 15000 })
      .catch(async () => { throw new Error(`erwartet "${text}", Partie: ${await history(page)} | ${await page.textContent("#status")}`); });
  }
  async function show(page, name, ms = 0) {
    await page.evaluate(() => window.__show("hand"));
    await page.waitForTimeout(350);
    await page.evaluate((n) => window.__show(n), name);
    await page.waitForTimeout(ms);
  }
  const de = (san) => san.replace(/^Q/, "D").replace(/^N/, "S").replace(/^B/, "L");
  async function playTo(page, plies) {
    for (let i = 1; i <= plies; i++) { await show(page, "p" + i); await until(page, de(meta.moves[i - 1])); }
  }
  const check = async (name, fn) => {
    const page = await open();
    try {
      await fn(page);
      if (page.errors.length) throw new Error(page.errors.join(" | "));
      console.log("ok  ", name);
    } catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0]); }
    await page.context().close();
  };
  const plain = (h) => h.replace(/\d+\./g, "").trim();

  for (const [part, who] of [[0, "König"], [1, "Turm"]]) {
    await check(`kurze und lange Rochade, ${who} zuerst mit langer Pause`, async (page) => {
      await playTo(page, 8);
      await show(page, `p9_part${part}`, 3500);
      await show(page, "p9");
      await until(page, "Lg4 O-O");
      await page.waitForTimeout(1500);
      await show(page, `p10_part${part}`, 3500);
      await show(page, "p10");
      await until(page, "O-O O-O-O");
      await page.waitForTimeout(1500);
      const h = plain(await history(page));
      if (!/Lg4 O-O ?O-O-O$/.test(h)) throw new Error("Partie: " + h);
    });
  }
  await check("angetippt: erst König, dann den eigenen Turm", async (page) => {
    await playTo(page, 8);
    await page.click('#board [data-sq="e1"]');
    await page.click('#board [data-sq="h1"]');
    await until(page, "O-O");
  });
  await check("Turm kaum sichtbar: Rochade nach kurzem Warten, späteres Umsetzen stört nicht", async (page) => {
    await playTo(page, 8);
    await show(page, "p9_part0");
    await until(page, "O-O");
    await show(page, "p9", 1500);                 // jetzt erst der Turm
    await show(page, "p10");
    await until(page, "O-O O-O-O");
  });
  await check("Turmzug allein bleibt ein Turmzug", async (page) => {
    await playTo(page, 8);
    await show(page, "p9_part1", 3500);
    await until(page, "Tf1");
    await page.waitForTimeout(3000);
    const h = await history(page);
    if (h.includes("O-O")) throw new Error("Partie: " + h);
  });

  await browser.close();
  server.close();
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
