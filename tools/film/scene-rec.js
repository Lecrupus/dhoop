// Records one animated scene from tools/film/scenes.html in real time (CDP screencast,
// 1920x1080, JPEG q92) and encodes it to H.264 at 30 fps.
//   node tools/film/scene-rec.js <spec.json>
//   spec: { "name": "hook", "dur": 10.5, "data": {...}, "cues": {...}, "out": "clips/.cut/scene-hook.mp4", "ffmpeg": "<path>" }
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const url = require("url");

(async () => {
  const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const dir = spec.out.replace(/\.mp4$/, "") + "-frames";
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  // start the scene only when recording starts, so every animation delay is measured from frame 0
  await page.addInitScript(s => { window.SCENE = s; }, { name: spec.name, data: spec.data || {}, cues: spec.cues || {} });
  const html = url.pathToFileURL(path.resolve(__dirname, "scenes.html")).href;
  await page.goto(html + "#" + spec.name, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: "@keyframes tick{from{opacity:.01}to{opacity:.02}} body::after{content:'';position:fixed;right:0;bottom:0;width:2px;height:2px;background:#000;animation:tick .07s infinite alternate}" });
  await page.evaluate(() => Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))));
  const cdp = await page.context().newCDPSession(page);
  const frames = [];
  cdp.on("Page.screencastFrame", async f => {
    const file = `f${String(frames.length).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(dir, file), Buffer.from(f.data, "base64"));
    frames.push({ file, t: f.metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080 });
  await page.evaluate(() => window.__go());          // the scene starts with the recording
  await new Promise(r => setTimeout(r, spec.dur * 1000 + 250));
  const tEnd = Date.now() / 1000;
  await cdp.send("Page.stopScreencast");
  await browser.close();
  const lines = [];
  frames.forEach((f, i) => {
    const d = i + 1 < frames.length ? frames[i + 1].t - f.t : Math.max(0.1, tEnd - f.t);
    lines.push(`file '${f.file}'`, `duration ${Math.max(d, 0.001).toFixed(4)}`);
  });
  lines.push(`file '${frames.at(-1).file}'`);
  fs.writeFileSync(path.join(dir, "frames.txt"), lines.join("\n") + "\n");
  execFileSync(spec.ffmpeg, ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", path.join(dir, "frames.txt"),
    "-vf", "fps=30,scale=1920:1080,format=yuv420p", "-t", String(spec.dur), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", spec.out]);
  fs.rmSync(dir, { recursive: true, force: true });
  console.log(`${spec.name}: ${frames.length} frames -> ${spec.out}`);
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
