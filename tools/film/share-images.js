// Share card (web/og.jpg) and README hero (docs/img/hero.png), taken from the running page.
//   node tools/film/share-images.js [baseURL]
const { chromium } = require("playwright");
const fs = require("fs");
(async () => {
  const base = process.argv[2] || "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/";
  const b = await chromium.launch(); fs.mkdirSync("docs/img", { recursive: true });
  let p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  await p.goto(base, { waitUntil: "networkidle" });
  await p.addStyleTag({ content: ".masthead{display:none}.letter{margin-top:34px}main{max-width:1060px}h1{font-size:5rem}.h1-hi{font-size:3.2rem}.lede{font-size:1.9rem}.lede-en{font-size:1.25rem}.stamp{width:210px}.stamp-t{font-size:3rem}" });
  await p.screenshot({ path: "web/og.jpg", type: "jpeg", quality: 84 });
  p = await b.newPage({ viewport: { width: 820, height: 1000 }, deviceScaleFactor: 1.5, reducedMotion: "reduce" });
  await p.goto(base, { waitUntil: "networkidle" });
  await p.click('button.sample[data-typed="164,96,78"]');
  await p.waitForFunction(() => document.querySelector("#card").dataset.level, null, { timeout: 30000 });
  await p.waitForTimeout(1500);
  await p.locator("#result").screenshot({ path: "docs/img/hero.png" });
  await b.close();
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
