// Ende-zu-Ende-Test der App gegen den Server in der Simulation.
//   cd boardgame-robot-arm/src
//   python -m remote.server --sim --token e2e-test-token-1 --app-dir ../../robot-arm-remote --time-scale 8
//   node ../../robot-arm-remote/tests/e2e.cjs            (braucht: npm i -g playwright)
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.env.APP_URL || "http://127.0.0.1:8765/";
const TOKEN = process.env.TOKEN || "e2e-test-token-1";
const OUT = process.env.OUT || path.join(__dirname, "screens");
const SHOTS = process.env.SHOTS !== "0";

let failed = 0;
async function step(name, fn) {
  try { await fn(); console.log("ok  ", name); }
  catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0]); }
}
async function shot(page, name) {
  if (!SHOTS) return;
  fs.mkdirSync(OUT, { recursive: true });
  await page.screenshot({ path: path.join(OUT, name + ".png"), fullPage: true, scale: "css" });
}
async function confirmOk(page) {
  await page.waitForSelector("#confirm[open]");
  await page.click("#cfOk");
  await page.waitForSelector("#confirm:not([open])", { state: "attached" });
}
const idle = async (page) => { await page.waitForTimeout(400); await page.waitForFunction(() => !document.querySelector("#jobBar") || document.querySelector("#jobBar").hidden, null, { timeout: 60000 }); };

(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const phoneCtx = await browser.newContext({ ...devices["iPhone 13"], colorScheme: "dark" });
  const phone = await phoneCtx.newPage();
  phone.on("pageerror", (e) => errors.push("phone: " + e.message));
  phone.on("console", (m) => { if (m.type() === "error") errors.push("phone console: " + m.text()); });

  await step("Koppeln per Link, Verbindung steht", async () => {
    await phone.goto(BASE + "#token=" + TOKEN);
    await phone.waitForSelector("#dot.ok", { timeout: 10000 });
    if (phone.url().includes("token")) throw new Error("Token steht noch in der Adresse");
  });
  await step("Kamerabild kommt an", async () => {
    await phone.waitForFunction(() => document.querySelector("#videoOff").hidden && document.querySelector("#video").naturalWidth > 0, null, { timeout: 10000 });
  });
  await step("Ohne Steuerung sind Befehle gesperrt", async () => {
    if (!(await phone.isDisabled('[data-cmd="park"]'))) throw new Error("Parken ist frei");
    if (await phone.isDisabled("#stopBtn")) throw new Error("Stopp gesperrt");
  });
  await step("Steuerung übernehmen", async () => {
    await phone.click("#ctlBtn");
    await phone.waitForFunction(() => document.querySelector("#ctlBtn").textContent === "Du steuerst");
  });
  await step("Einschalten mit Bestätigung", async () => {
    await phone.click("#torqueSw");
    await confirmOk(phone);
    await phone.waitForFunction(() => document.querySelector("#torqueSw").checked, null, { timeout: 30000 });
    await idle(phone);
  });
  await shot(phone, "1-steuern-iphone-dunkel");

  await step("Zug e2-e4 am Brett", async () => {
    await phone.click('.tabbar [data-tab="chess"]');
    await phone.click('[data-sq="e2"]');
    await phone.waitForFunction(() => document.querySelector('[data-sq="e4"]').classList.contains("target"));
    await phone.click('[data-sq="e4"]');
    await phone.waitForSelector("#doMove:not([hidden])");
    await phone.click("#doMove");
    await phone.waitForSelector("#jobBar:not([hidden])", { timeout: 10000 });
    await shot(phone, "2-schach-faehrt");
    await phone.waitForFunction(() => document.querySelector("#history").textContent.includes("e4"), null, { timeout: 60000 });
    await idle(phone);
  });
  await step("Schwarz zieht e7-e5 (Schach-Zustand)", async () => {
    await phone.click('[data-sq="e7"]');
    await phone.click('[data-sq="e5"]');
    await phone.click("#doMove");
    await phone.waitForFunction(() => document.querySelector("#history").textContent.includes("e5"), null, { timeout: 60000 });
    await idle(phone);
  });
  await shot(phone, "3-schach-iphone");

  await step("Tippen hoch und Greifer", async () => {
    await phone.click('.tabbar [data-tab="control"]');
    await phone.click('[data-jog="zup"]');
    await idle(phone);
    await phone.click('#tab-control [data-cmd="grip"][data-args=\'{"width":40}\']');
    await idle(phone);
    await phone.waitForFunction(() => document.querySelector("#gripOut").textContent.startsWith("40"));
  });

  // ---------------------------------------------------- zweites Geraet (Laptop, hell)
  const lapCtx = await browser.newContext({ viewport: { width: 1280, height: 860 }, colorScheme: "light" });
  const lap = await lapCtx.newPage();
  lap.on("pageerror", (e) => errors.push("laptop: " + e.message));
  await step("Laptop als Zuschauer", async () => {
    await lap.goto(BASE + "#token=" + TOKEN);
    await lap.waitForSelector("#dot.ok");
    await lap.waitForFunction(() => document.querySelector("#connSub").textContent.includes("Steuert: iPhone"));
    if (!(await lap.isDisabled('[data-cmd="scan"]'))) throw new Error("Zuschauer kann fahren");
  });
  await step("Zuschauer darf Stopp", async () => {
    await lap.click("#stopBtn");
    await lap.waitForSelector(".toast");
  });
  await lap.click('.tabbar [data-tab="chess"]');
  await lap.waitForTimeout(600);
  await shot(lap, "4-laptop-hell-schach");

  // ---------------------------------------------------- Stoerfall
  await step("Stopp mitten im Zug -> Störfall -> zurücknehmen", async () => {
    await phone.click('.tabbar [data-tab="chess"]');
    await phone.click('[data-sq="g1"]');
    await phone.click('[data-sq="f3"]');
    await phone.click("#doMove");
    await phone.waitForFunction(() => { const bar = document.querySelector("#jobBar"); const s = document.querySelector("#jobStep").textContent; const f = parseFloat(document.querySelector("#jobFill").style.width); return !bar.hidden && s.startsWith("Nf3") && f > 25; }, null, { timeout: 30000 });
    await phone.click("#stopBtn");
    await phone.waitForSelector("#faultBox:not([hidden])", { timeout: 10000 });
    await phone.waitForFunction(() => document.querySelector("#doMove").disabled);
    await shot(phone, "5-stoerfall");
    await phone.click("#faultFree");
    await phone.waitForFunction(() => document.querySelector(".toast.ok") && document.querySelector(".toast.ok").textContent.includes("frei"), null, { timeout: 30000 });
    await idle(phone);
    await phone.click("#faultUndo");
    await confirmOk(phone);
    await phone.waitForSelector("#faultBox[hidden]", { state: "attached", timeout: 10000 });
    await phone.waitForFunction(() => !document.querySelector("#history").textContent.includes("Nf3"));
  });
  await step("Status-Seite zeigt Servos", async () => {
    await phone.click('.tabbar [data-tab="status"]');
    await phone.waitForFunction(() => document.querySelectorAll("#servoTbl tbody tr").length === 9);
  });
  await shot(phone, "6-status-iphone");
  await step("Status zeigt Versorgung 12 V / 5 V", async () => {
    await phone.waitForFunction(() => document.querySelectorAll("#powerList .rail").length === 2);
    await phone.waitForFunction(() => document.querySelector("#gripText").textContent.includes("Gegriffen"));
  });
  await shot(phone, "6b-status-versorgung");

  // ---------------------------------------------------- Spiel gegen den Roboter
  await step("Partie gegen den Roboter starten (scannt das Brett)", async () => {
    await phone.click('.tabbar [data-tab="chess"]');
    await phone.click('#robotSeg [data-c="b"]');
    await phone.click("#playStart");
    await confirmOk(phone);
    await phone.waitForSelector("#playRun:not([hidden])", { timeout: 20000 });
    await phone.waitForFunction(() => !document.querySelector("#viewBlock").hidden, null, { timeout: 90000 });
    await idle(phone);
    await phone.waitForFunction(() => document.querySelector("#playTitle").textContent === "Sie sind am Zug");
  });
  await step("Mensch zieht (Sim), Roboter erkennt den Zug", async () => {
    await phone.click("#simHuman");
    await phone.waitForTimeout(400);
    await phone.click("#detectBtn");
    await phone.waitForSelector("#guessSheet:not([hidden])", { timeout: 90000 });
    const t = await phone.textContent("#guessTitle");
    if (!t.startsWith("Erkannt:")) throw new Error(t + " / " + (await phone.textContent("#guessText")));
  });
  await shot(phone, "7-zug-erkannt");
  await step("Bestätigen -> Roboter antwortet", async () => {
    await phone.click("#guessOk");
    await phone.waitForFunction(() => document.querySelectorAll("#history li").length === 1 && document.querySelector("#history li").textContent.trim().split(" ").length === 2, null, { timeout: 120000 });
    await idle(phone);
    await phone.waitForFunction(() => document.querySelector("#playTitle").textContent === "Sie sind am Zug");
    if (await phone.isDisabled("#detectBtn")) throw new Error("Referenz nach dem Roboterzug fehlt");
  });
  await shot(phone, "8-roboter-hat-geantwortet");
  await step("Zug von Hand eingeben (Antippen) im Spielmodus", async () => {
    await phone.click('[data-sq="g1"]');
    await phone.click('[data-sq="f3"]');
    await phone.waitForFunction(() => document.querySelector("#doMove").textContent === "Das war mein Zug");
    await phone.click("#doMove");
    await phone.waitForFunction(() => document.querySelector("#history").textContent.includes("Nf3"), null, { timeout: 60000 });
    await idle(phone);
    await phone.click("#playStop");
    await phone.waitForSelector("#playIdle:not([hidden])");
  });
  await step("Escape-Taste ist Stopp (Laptop)", async () => {
    await lap.keyboard.press("Escape");
    await lap.waitForTimeout(300);
  });
  await step("Steuerung abgeben", async () => {
    await phone.click("#ctlBtn");
    await phone.waitForFunction(() => document.querySelector("#ctlBtn").textContent === "Steuern");
  });

  await browser.close();
  if (errors.length) { failed++; console.log("FAIL Browser-Fehler:\n  " + errors.join("\n  ")); }
  console.log(failed ? `\n${failed} Fehler` : "\nalles ok");
  process.exit(failed ? 1 : 0);
})();
