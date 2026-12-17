// Records the live website for the demo video in a clean headless browser (no tabs,
// no address bar, no personal windows). Frames come from Chrome's screencast at
// JPEG q92 in real time; nothing is sped up here (any time cut is made and labelled in cut.py).
// A drawn cursor glides to each control before it is pressed, so viewers can follow.
//   node tools/film/site-shots.js photo    -> clips/W1-site-photo/
//   node tools/film/site-shots.js escalate -> clips/W2-site-escalate/
// Each folder gets frames/*.jpg, frames.txt (ffmpeg concat list), marks.txt (seconds\tlabel),
// audio-*.mp3 (the Hindi Polly reply the page played) and result.json (API responses).
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const SITE = process.env.DHOOP_URL || "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/";
const PHOTO = process.env.DHOOP_PHOTO || "eval/photos/real-02.jpg";
const shot = process.argv[2];
const out = { photo: "clips/W1-site-photo", escalate: "clips/W2-site-escalate" }[shot];
if (!out) { console.error("usage: site-shots.js photo|escalate"); process.exit(2); }
const sleep = ms => new Promise(r => setTimeout(r, ms));

const CURSOR_CSS = `
#film-cursor{position:fixed;left:0;top:0;width:26px;height:26px;z-index:99999;pointer-events:none;transform:translate(-100px,-100px);
  transition:transform .75s cubic-bezier(.16,1,.3,1)}
#film-cursor svg{width:26px;height:26px;filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
#film-cursor i{position:absolute;left:-17px;top:-17px;width:34px;height:34px;border-radius:50%;border:3px solid #e47c1c;opacity:0}
#film-cursor.press i{animation:film-ping .6s ease-out}
@keyframes film-ping{0%{opacity:.9;transform:scale(.4)}100%{opacity:0;transform:scale(1.6)}}
@keyframes dhoopfilm{from{opacity:.01}to{opacity:.02}}
body::after{content:'';position:fixed;right:0;bottom:0;width:2px;height:2px;background:#000;animation:dhoopfilm .07s infinite alternate}`;

(async () => {
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(path.join(out, "frames"), { recursive: true });
  const browser = await chromium.launch();
  // 1280x720 CSS at 1.5x = 1920x1080 frames: the letter column reads large.
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5, locale: "en-IN" })).newPage();

  page.on("response", async r => {
    if (!/\/api\/(try|demo\/[^/]+\/recheck)$/.test(new URL(r.url()).pathname)) return;
    try {
      const j = await r.json();
      if (j.audio_b64) fs.writeFileSync(path.join(out, `audio-${Date.now()}.mp3`), Buffer.from(j.audio_b64, "base64"));
      delete j.audio_b64;
      fs.appendFileSync(path.join(out, "result.json"), JSON.stringify(j) + "\n");
    } catch (e) { /* non-JSON */ }
  });

  await page.goto(SITE, { waitUntil: "networkidle" });
  await page.addStyleTag({ content: CURSOR_CSS });
  await page.evaluate(() => {
    const c = document.createElement("div"); c.id = "film-cursor";
    c.innerHTML = '<i></i><svg viewBox="0 0 24 24"><path d="M3 2l7.5 19 2.6-7.9L21 10.5z" fill="#fff" stroke="#18294d" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.body.appendChild(c);
  });
  await sleep(600);

  const cdp = await page.context().newCDPSession(page);
  const frames = [];
  cdp.on("Page.screencastFrame", async f => {
    const file = `f${String(frames.length).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(out, "frames", file), Buffer.from(f.data, "base64"));
    frames.push({ file, t: f.metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080 });
  const t0 = Date.now();
  const mark = label => fs.appendFileSync(path.join(out, "marks.txt"), `${((Date.now() - t0) / 1000).toFixed(2)}\t${label}\n`);
  const smooth = async (sel, block = "start") => { await page.locator(sel).first().evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), block); await sleep(1000); };
  const glide = async sel => {
    const b = await page.locator(sel).first().boundingBox();
    if (!b) return;
    await page.evaluate(([x, y]) => { document.getElementById("film-cursor").style.transform = `translate(${x}px,${y}px)`; }, [b.x + b.width / 2, b.y + b.height / 2]);
    await sleep(850);
  };
  const press = async (sel, act) => {
    await page.locator(sel).first().scrollIntoViewIfNeeded(); await sleep(250);
    await glide(sel);
    await page.evaluate(() => { const c = document.getElementById("film-cursor"); c.classList.remove("press"); void c.offsetWidth; c.classList.add("press"); });
    await sleep(160);
    await (act ? act() : page.click(sel));
  };
  const answered = () => page.waitForFunction(() => !document.querySelector("#result").hidden && document.querySelector("#card").dataset.level, null, { timeout: 40000 });

  if (shot === "photo") {
    mark("hero"); await sleep(2500);
    await press("#upload-btn", () => page.setInputFiles("#photo", PHOTO)); mark("upload");
    await page.waitForSelector("#readings.pending", { timeout: 10000 }).catch(() => {});
    await sleep(300); await smooth("#result"); mark("reading");
    await answered(); mark("answer"); await sleep(4500);
    await smooth("#readings", "center"); mark("numbers"); await sleep(3500);
    await press("#play"); mark("play"); await sleep(3000);
    await smooth("#forecast", "center"); mark("strip"); await sleep(6500);
    await smooth("#aws", "start"); mark("aws"); await sleep(5500);
  } else {
    await smooth("#try"); mark("try"); await sleep(1200);
    await press('button.sample[data-typed="186,104,88"]'); mark("tap-186");
    await answered(); await sleep(300); await smooth("#result"); mark("red"); await sleep(4000);
    await smooth("#escalate"); mark("rest");
    await page.waitForSelector("#recheck:not([hidden])", { timeout: 90000 }); mark("recheck"); await sleep(1500);
    await press('#recheck [data-re="184,102,86"]'); mark("tap-184");
    await page.waitForSelector("#phone:not([hidden])", { timeout: 90000 }); mark("alert");
    await smooth("#phone", "center"); await sleep(3500);
    await press("#ack"); mark("ack");
    await page.waitForSelector("#esc-done:not([hidden])", { timeout: 90000 }); mark("done");
    await smooth("#esc-done", "center"); await sleep(4500);
  }

  const tEnd = Date.now() / 1000;
  await cdp.send("Page.stopScreencast");
  await sleep(300);
  const lines = [];
  frames.forEach((f, i) => {
    const d = i + 1 < frames.length ? frames[i + 1].t - f.t : Math.max(0.1, tEnd - f.t);
    lines.push(`file 'frames/${f.file}'`, `duration ${Math.max(d, 0.001).toFixed(4)}`);
  });
  lines.push(`file 'frames/${frames[frames.length - 1].file}'`);
  fs.writeFileSync(path.join(out, "frames.txt"), lines.join("\n") + "\n");
  console.log(`${shot}: ${frames.length} frames, ${(tEnd - frames[0].t).toFixed(1)} s`);
  await browser.close();
})().catch(e => { console.error("ERR", e.message.split("\n")[0]); process.exit(1); });
