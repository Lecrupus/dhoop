// Records the live website for the demo video in a clean headless browser (no tabs,
// no address bar, no personal windows). Frames come from Chrome's screencast at
// JPEG q92; real time is kept, nothing is sped up.
//   node tools/film/site-shots.js photo   -> clips/W1-site-photo/   (real photo -> Bedrock)
//   node tools/film/site-shots.js escalate -> clips/W2-site-escalate/ (one-take Step Functions run)
// Each folder gets frames/*.jpg, frames.txt (ffmpeg concat list), audio.mp3 (the Hindi
// Polly reply the page played) and result.json (the /api/try response, minus audio).
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const SITE = process.env.DHOOP_URL || "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/";
const PHOTO = process.env.DHOOP_PHOTO || "eval/photos/real-02.jpg";
const shot = process.argv[2];
const out = { photo: "clips/W1-site-photo", escalate: "clips/W2-site-escalate" }[shot];
if (!out) { console.error("usage: site-shots.js photo|escalate"); process.exit(2); }

const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(path.join(out, "frames"), { recursive: true });
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1324, height: 745 }, deviceScaleFactor: 1920 / 1324, locale: "en-IN" })).newPage();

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
  await page.addStyleTag({ content: "*{caret-color:transparent} @keyframes dhoopfilm{from{opacity:.01}to{opacity:.02}} body::after{content:'';position:fixed;right:0;bottom:0;width:2px;height:2px;background:#000;animation:dhoopfilm .07s infinite alternate}" });
  await sleep(800);

  // screencast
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
  // keep frames flowing while the page is still (screencast only sends on change)
  const tick = setInterval(() => page.evaluate(() => { document.body.dataset.t = Date.now(); }).catch(() => {}), 66);
  const smooth = async (sel, block = "start") => { await page.locator(sel).first().evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), block); await sleep(900); };

  if (shot === "photo") {
    mark("hero"); await sleep(3000);
    await smooth("#try"); mark("try"); await sleep(1500);
    await page.click("details.more-inputs summary"); await sleep(1200);
    mark("upload");
    await page.setInputFiles("#photo", PHOTO);
    await page.waitForFunction(() => !document.querySelector("#result").hidden && document.querySelector("#read-as").textContent.trim().length > 0, null, { timeout: 30000 });
    await sleep(300); await smooth("#result"); mark("result"); await sleep(5000);
    await smooth("#strip", "center"); mark("strip"); await sleep(5000);
    await page.click("#trail-box summary"); await sleep(400);
    await smooth("#trail-box", "center"); mark("trail"); await sleep(6000);
  } else {
    await smooth("#try"); mark("try"); await sleep(2000);
    await page.click('button.sample[data-typed="186,104,88"]'); mark("tap-186");
    await page.waitForFunction(() => !document.querySelector("#result").hidden && document.querySelector("#read-as").textContent.trim().length > 0, null, { timeout: 30000 });
    await sleep(300); await smooth("#result"); mark("red"); await sleep(4000);
    await smooth("#escalate"); mark("rest");
    await page.waitForSelector("#recheck:not([hidden])", { timeout: 90000 }); mark("recheck"); await sleep(2000);
    await page.click('#recheck [data-re="184,102,86"]'); mark("tap-184");
    await page.waitForSelector("#phone:not([hidden])", { timeout: 90000 }); mark("alert");
    await smooth("#phone", "center"); await sleep(3500);
    await page.click("#ack"); mark("ack");
    await page.waitForSelector("#esc-done:not([hidden])", { timeout: 90000 }); mark("done");
    await smooth("#escalate", "center"); await sleep(4000);
  }

  clearInterval(tick);
  const tEnd = Date.now() / 1000;
  await cdp.send("Page.stopScreencast");
  await sleep(300);
  // concat list with real durations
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
