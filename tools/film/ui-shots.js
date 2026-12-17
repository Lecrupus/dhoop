// Screenshots of the page at several widths and states, for design review.
//   node tools/film/ui-shots.js <baseURL> <outDir> [states...]
const { chromium } = require("playwright");
const [base, out, ...want] = process.argv.slice(2);
const widths = [360, 390, 768, 1024, 1440];
(async () => {
  const b = await chromium.launch();
  const shot = async (w, name, fn) => {
    const p = await b.newPage({ viewport: { width: w, height: w < 700 ? 800 : 900 }, reducedMotion: "reduce" });
    const errs = []; p.on("pageerror", e => errs.push(e.message)); p.on("console", m => m.type() === "error" && errs.push(m.text()));
    await p.goto(base, { waitUntil: "networkidle" });
    if (fn) await fn(p);
    await p.waitForTimeout(600);
    const over = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    await p.screenshot({ path: `${out}/${name}-${w}.png`, fullPage: true });
    console.log(name, w, over ? "OVERFLOW" : "ok", errs.length ? "ERRORS: " + errs.join(" | ").slice(0, 300) : "");
    await p.close();
  };
  const yellow = async p => { await p.click('button.sample[data-typed="164,96,78"]'); await p.waitForFunction(() => document.querySelector("#card").dataset.level, null, { timeout: 30000 }); };
  const red = async p => { await p.click('button.sample[data-typed="186,104,88"]'); await p.waitForSelector("#escalate:not([hidden]) #states li", { timeout: 30000 }); };
  for (const w of (want.includes("initial") || !want.length ? widths : [])) await shot(w, "initial", null);
  for (const w of (want.includes("yellow") ? [390, 1440] : [])) await shot(w, "yellow", yellow);
  for (const w of (want.includes("red") ? [390] : [])) await shot(w, "red", red);
  await b.close();
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
