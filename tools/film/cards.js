// Renders 1920x1080 PNGs from HTML snippets (Chromium shapes Devanagari correctly).
//   node tools/film/cards.js <spec.json>   spec: [{ "out": "path.png", "html": "...", "transparent": true }]
const { chromium } = require("playwright");
const fs = require("fs");

const CSS = `@import url('https://fonts.googleapis.com/css2?family=Kalam:wght@700&family=Mukta:wght@400;500;700;800&display=swap');

*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1920px;height:1080px;font-family:"Segoe UI","Nirmala UI",system-ui,sans-serif;color:#1d2230}
.hi,[lang=hi]{font-family:"Nirmala UI","Segoe UI",sans-serif}
.bg{position:absolute;inset:0;background:linear-gradient(160deg,#f7efe2 0%,#f1dfc4 100%)}
.cap{position:absolute;left:50%;bottom:54px;transform:translateX(-50%);max-width:1560px;padding:18px 34px;border-radius:18px;
  background:rgba(17,20,31,.86);color:#fff;font-size:40px;line-height:1.3;text-align:center;font-weight:500}
.cap small{display:block;font-size:30px;color:#f2c58a;margin-top:6px;font-weight:400}
.badge{position:absolute;top:34px;right:40px;padding:10px 20px;border-radius:999px;background:rgba(17,20,31,.82);color:#ffd9a0;font-size:26px}
.side{position:absolute;left:860px;top:150px;width:960px}
.kick{font-size:30px;letter-spacing:.04em;text-transform:uppercase;color:#a3611a;font-weight:600}
.big{font-size:76px;line-height:1.1;font-weight:700;margin-top:14px}
.mid{font-size:40px;line-height:1.35;margin-top:24px;color:#333a4a}
.src{font-size:24px;color:#6b6257;margin-top:26px}
.sun{color:#e8922e}
table{border-collapse:collapse;margin-top:34px;font-size:38px}
td{padding:12px 24px 12px 0;vertical-align:top}
td.s{font-weight:700;white-space:nowrap}
.tally{position:absolute;left:120px;right:120px;top:90px}
.row{display:flex;gap:40px;margin-top:40px}
.box{flex:1;border-radius:28px;padding:36px 40px;background:#fff;box-shadow:0 6px 30px rgba(80,50,10,.12)}
.box.before{background:#e9edf3}
.box .n{font-size:110px;font-weight:800;line-height:1}
.box .l{font-size:34px;margin-top:14px;color:#3b4252}
.gain{font-size:64px;font-weight:800;color:#2f7d32;margin-top:34px}
.facts{font-size:31px;line-height:1.55;margin-top:30px;color:#2d3340}
.url{font-size:34px;margin-top:22px;font-weight:600}

.stage{position:absolute;inset:0;background:#c9d9e8}
.label{position:absolute;left:1100px;top:60px;right:60px;font:700 28px/1.3 "Mukta",sans-serif;color:#364b70;letter-spacing:.02em}
.calls{position:absolute;left:1100px;right:60px;top:140px;list-style:none;margin:0;padding:0;counter-reset:c}
.calls li{counter-increment:c;position:relative;padding:18px 22px 18px 86px;margin-bottom:16px;border:3px solid #8ea6c2;border-radius:6px;background:#dce7f1;color:#364b70}
.calls li::before{content:counter(c);position:absolute;left:22px;top:18px;width:46px;height:46px;border-radius:50%;border:3px solid #8ea6c2;display:grid;place-items:center;font:800 24px "Mukta",sans-serif}
.calls li b{display:block;font:700 31px/1.25 "Mukta",sans-serif;color:#18294d}
.calls li span{display:block;font:700 30px/1.3 "Kalam","Nirmala UI",cursive;margin-top:4px}
.calls li.now{border-color:#18294d;background:#fdfcf8}
.calls li.now::before{background:#e47c1c;border-color:#e47c1c;color:#18294d}
.chip{position:absolute;padding:10px 20px;border-radius:6px;background:#4a3b72;color:#fff;font:700 26px/1.2 "Mukta",sans-serif;box-shadow:0 6px 16px -8px rgba(0,0,0,.5)}
.cap{position:absolute;padding:16px 30px;border-radius:12px;background:rgba(17,20,31,.88);color:#fff;font:500 38px/1.3 "Mukta","Nirmala UI",sans-serif;text-align:center}
.cap small{display:block;font-size:28px;color:#f2c58a;margin-top:6px;font-weight:400}
.cap [lang=hi]{font-family:"Nirmala UI","Mukta",sans-serif}
`;

(async () => {
  const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  for (const c of spec) {
    await page.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head><body${c.transparent ? ' style="background:transparent"' : ""}>${c.html}</body></html>`);
    await page.waitForLoadState('networkidle').catch(() => {}); await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: c.out, omitBackground: !!c.transparent });
  }
  await browser.close();
  console.log(`rendered ${spec.length} cards`);
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
