// Dhoop judge page. Vanilla JS, no build step. Same API the Telegram bot's code runs behind.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const SIM_HOUR = 6, FIRST = 5, LAST = 13;
let lastResult = null, demoTimer = null, previewUrl = null;
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const deg = c => (c == null ? "–" : `${Number(c).toFixed(1)}°`);
const icon = id => `<svg aria-hidden="true"><use href="#${id}"/></svg>`;

// ---------- api ----------
async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch (e) {
    const err = new Error("network"); err.hi = "इंटरनेट से जुड़ नहीं पाई। नेटवर्क देखकर दोबारा कोशिश कीजिए।"; err.en = "Network error: could not reach Dhoop."; throw err;
  }
  const data = await r.json().catch(() => ({ error: "Bad response from the server." }));
  if (!r.ok && !data.ok) {
    const err = new Error(data.error || `HTTP ${r.status}`);
    err.status = r.status;
    err.hi = r.status === 429 ? "आज के डेमो की सीमा पूरी हो गई। कल फिर आज़माइए, या Telegram बॉट इस्तेमाल कीजिए।"
      : r.status >= 500 ? "हमारी तरफ़ कुछ गड़बड़ हुई। थोड़ी देर बाद दोबारा कोशिश कीजिए।" : "जाँच नहीं हो पाई।";
    err.en = data.error || `HTTP ${r.status}`;
    throw err;
  }
  return data;
}

// ---------- start ----------
async function init() {
  try {
    const cfg = await api("/api/config");
    $("#city").innerHTML = Object.entries(cfg.cities).map(([k, v]) => `<option value="${esc(k)}">${esc(v)} · ${esc(k[0].toUpperCase() + k.slice(1))}</option>`).join("");
    if (cfg.bot_username) $("#tg").href = `https://t.me/${encodeURIComponent(cfg.bot_username)}`;
    $("#foot-meta").textContent = `Region ${cfg.region} · Reader: Amazon Bedrock ${cfg.models.filter(Boolean).join(" → ")} → Rekognition · Voice: Polly ${cfg.voice.VoiceId} · Version ${cfg.version} · Weather: Open-Meteo.com (CC BY 4.0) · Team DweepLakhsa`;
  } catch (e) { /* keep the Patna default */ }
  loadStamp();
  loadStats();
}

const cityHi = () => ($("#city").selectedOptions[0]?.textContent || "पटना").split(" · ")[0];
const cityEn = () => ($("#city").selectedOptions[0]?.textContent || "Patna").split(" · ")[1] || "Patna";

async function loadStamp() {
  $("#stamp-city").textContent = cityHi();
  $("#stamp-temp").textContent = "–";
  try {
    const f = await api(`/api/forecast?city=${encodeURIComponent($("#city").value)}`);
    const h = (f.forecast || []).find(x => x.hour === SIM_HOUR);
    $("#stamp-temp").textContent = h ? deg(h.temp_c) : "–";
    $("#stamp-cap").textContent = h ? "Today's real 6 AM forecast · Open-Meteo" : "Forecast unavailable right now";
  } catch (e) { $("#stamp-cap").textContent = "Forecast unavailable right now"; }
}
$("#city").addEventListener("change", loadStamp);

// ---------- inputs ----------
$$(".sample").forEach(b => b.addEventListener("click", () => {
  $$(".sample").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  check({ typed: b.dataset.typed.split(",").map(Number) }, b, { source: "sample" });
}));

$("#typed-form").addEventListener("submit", e => {
  e.preventDefault();
  const f = e.target, err = $("#typed-err");
  const v = n => f.elements[n].value.trim();
  const bad = [];
  ["s", "d"].forEach(n => { const ok = /^\d{2,3}$/.test(v(n)); f.elements[n].setAttribute("aria-invalid", String(!ok)); if (!ok) bad.push(n); });
  const p = v("p"); const pOk = !p || /^\d{2,3}$/.test(p); f.elements.p.setAttribute("aria-invalid", String(!pOk));
  if (bad.length || !pOk) { err.hidden = false; err.textContent = "ऊपर और नीचे वाला नंबर 2–3 अंकों में लिखिए (धड़कन चाहें तो)।"; return; }
  if (Number(v("s")) <= Number(v("d"))) { err.hidden = false; err.textContent = "ऊपर वाला नंबर नीचे वाले से बड़ा होता है। दोबारा देखिए।"; f.elements.s.setAttribute("aria-invalid", "true"); return; }
  err.hidden = true;
  $$(".sample").forEach(x => x.setAttribute("aria-pressed", "false"));
  check({ typed: [Number(v("s")), Number(v("d")), p ? Number(p) : null] }, e.submitter, { source: "typed" });
});

$("#photo").addEventListener("change", async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  $$(".sample").forEach(x => x.setAttribute("aria-pressed", "false"));
  if (!file.type.startsWith("image/")) { showFailure("यह फ़ोटो नहीं लगती। BP मशीन की स्क्रीन की फ़ोटो चुनिए।", "That file is not an image."); return; }
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  let b64;
  try { b64 = await shrink(previewUrl); } catch (err) { showFailure("यह फ़ोटो खुल नहीं पाई। दूसरी फ़ोटो लीजिए।", "Could not open that image."); return; }
  check({ image_b64: b64 }, $("#upload-btn"), { source: "photo" });
});

function shrink(url, max = 1280) {   // keep uploads small: resize to <=1280 px JPEG
  return new Promise((res, rej) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      res(c.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = rej;
    img.src = url;
  });
}

$("#fix-btn").addEventListener("click", () => {
  const rd = lastResult?.reading || {};
  const box = $("#type-box"), f = $("#typed-form");
  box.open = true;
  if ((lastResult?.symptoms || []).includes("chest_pain")) $("#chest").checked = true;   // correcting a number must not drop the symptom
  f.elements.s.value = rd.systolic ?? ""; f.elements.d.value = rd.diastolic ?? ""; f.elements.p.value = rd.pulse ?? "";
  box.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
  f.elements.s.focus({ preventScroll: true });
});

// ---------- check ----------
async function check(input, btn, { source } = {}) {
  clearInterval(demoTimer);
  pull(null);
  $("#escalate").hidden = true;
  const res = $("#result"), card = $("#card");
  res.hidden = false;
  card.dataset.level = ""; card.classList.remove("has-pm");
  $("#postmark").classList.remove("landed");
  $("#card-title").textContent = ""; $("#level-tag").textContent = ""; $("#card-hi").textContent = ""; $("#card-en").textContent = "";
  $("#next").hidden = true; $("#readings").hidden = true; $("#readings").classList.remove("show", "pending");
  $("#strip").innerHTML = ""; $("#gain").textContent = ""; $("#strip-note").textContent = "";
  $("#forecast").hidden = true;      // shown again only with a real answer
  setLevelIcon("i-sun");
  const prev = $("#preview"), rds = $("#readings");
  rds.classList.remove("pending");
  if (source === "photo" && previewUrl) {
    prev.hidden = false; prev.innerHTML = `<img src="${previewUrl}" alt="The BP photo you chose">`;
    rds.hidden = false; rds.classList.add("pending");
    ["#r-s", "#r-d", "#r-p"].forEach(id => { $(id).textContent = "…"; });
    $("#read-as").textContent = "फ़ोटो से नंबर पढ़े जा रहे हैं…"; $("#fix-btn").hidden = true;
  } else { prev.hidden = true; prev.innerHTML = ""; }
  $("#progress").hidden = false;
  $("#progress-t").textContent = source === "photo" ? "फ़ोटो पढ़ रही हूँ… (Amazon Bedrock)" : "देख रही हूँ…";
  resetVoice();
  resetFlow();
  if (btn) { btn.disabled = true; btn.setAttribute("aria-busy", "true"); }
  res.scrollIntoView({ block: "start", behavior: reduceMotion ? "auto" : "smooth" });
  try {
    const body = { ...input, city: $("#city").value, sim_hour: SIM_HOUR, symptoms: $("#chest").checked ? ["chest_pain"] : [] };
    const r = await api("/api/try", body);
    lastResult = r;
    $("#chest").checked = false;      // it belonged to this check, not the next one
    render(r);
    playAudio(r);
    if (r.demo_id) startDemo(r.demo_id, r.decision.level);
  } catch (e) {
    showFailure(e.hi || "जाँच नहीं हो पाई।", e.en || e.message);
  } finally {
    $("#progress").hidden = true;
    if (btn) { btn.disabled = false; btn.removeAttribute("aria-busy"); }
  }
}

function showFailure(hi, en) {
  $("#result").hidden = false;
  $("#progress").hidden = true;
  const card = $("#card");
  card.dataset.level = "unreadable";
  setLevelIcon("i-alert");
  $("#level-tag").textContent = "Couldn't check";
  $("#card-title").textContent = "कुछ गड़बड़ हुई";
  $("#card-hi").textContent = hi;
  $("#card-en").innerHTML = `<span class="err">${esc(en)}</span> Nothing was guessed.`;
  $("#voice").hidden = true;
  $("#readings").hidden = true;
}

// ---------- render ----------
const LEVEL = {
  green: { tag: "Walk now", icon: "i-walk" },
  yellow: { tag: "Wait for the sun", icon: "i-sun" },
  red: { tag: "No walk: rest", icon: "i-rest" },
  emergency: { tag: "Emergency: call 112", icon: "i-alert" },
  unreadable: { tag: "New photo needed", icon: "i-retake" },
};
function setLevelIcon(id) { $("#level-icon").innerHTML = `<svg><use href="#${id}"/></svg>`; }

const PROBLEM = {      // the reader's reasons, in words
  not_a_bp_screen: "this does not look like a BP machine's screen", readings_differ: "two readings of the photo gave different numbers",
  no_reading_shown: "no numbers are showing on the screen", blurry: "the photo is blurry", glare: "there is glare on the screen",
  cut_off: "part of the screen is cut off", unreadable: "the numbers are not clear",
};
const problemText = p => PROBLEM[p] || PROBLEM.unreadable;
// In a warning, 112 is a call link. Never when it is a BP number such as 186/112.
const callable = text => esc(text).replace(/(?<![\/\d])112(?![\/\d])/g, '<a href="tel:112">112</a>');

function render(r) {
  const card = $("#card");
  if (!r.ok && r.problem === "typed_implausible") {
    card.dataset.level = "unreadable";
    setLevelIcon("i-alert");
    $("#level-tag").textContent = "Check the numbers";
    $("#card-title").textContent = "नंबर दोबारा देखिए";
    $("#card-hi").textContent = r.retake_hi;
    $("#card-en").textContent = `${r.reading.systolic}/${r.reading.diastolic} is not a reading a home BP machine can show, so nothing was decided. Please type the numbers again.`;
    $("#next").hidden = true; $("#readings").hidden = true;
    renderFlow(r); renderTrail(r);
    return;
  }
  if (!r.ok) {
    card.dataset.level = "unreadable";
    setLevelIcon(LEVEL.unreadable.icon);
    $("#level-tag").textContent = LEVEL.unreadable.tag;
    $("#card-title").textContent = "नई फ़ोटो भेजिए";
    $("#card-hi").textContent = r.retake_hi || "स्क्रीन साफ़ नहीं दिखी। रोशनी में सीधे ऊपर से फ़ोटो लीजिए।";
    $("#card-en").textContent = `Not read: ${problemText(r.problem)}. Nothing was guessed. Retake the photo or type the numbers.`;
    $("#next").hidden = false; $("#next").innerHTML = `${icon("i-retake")} फ़ोटो दोबारा लीजिए, या नंबर लिखिए`;
    $("#readings").hidden = true;
    renderFlow(r);
    renderTrail(r);
    return;
  }
  const d = r.decision, rd = r.reading, L = LEVEL[d.level] || LEVEL.red;
  card.dataset.level = d.level;
  setLevelIcon(L.icon);
  $("#level-tag").textContent = L.tag;
  $("#card-title").textContent = d.title_hi;
  if (d.level === "red" || d.level === "emergency") $("#card-hi").innerHTML = callable(d.card_hi); else $("#card-hi").textContent = d.card_hi;
  $("#card-en").textContent = `${d.title_en}. ${d.detail_en}`;
  const nx = nextAction(d);
  $("#next").hidden = !nx; if (nx) $("#next").innerHTML = nx.tel ? `<a href="tel:${nx.tel}">${icon(nx.icon)} <span>${esc(nx.text)}<small lang="en">Tap to call ${nx.tel}</small></span></a>` : `${icon(nx.icon)} ${esc(nx.text)}`;

  $("#r-s").textContent = rd.systolic; $("#r-d").textContent = rd.diastolic; $("#r-p").textContent = rd.pulse ?? "–";
  const via = { bedrock: "फ़ोटो से पढ़ा गया (Amazon Bedrock). AI की रीडिंग है, एक बार मिलाइए।", rekognition: "फ़ोटो से पढ़ा गया (Amazon Rekognition). एक बार मिलाइए।", typed: "लिखे हुए नंबर" }[rd.path] || rd.path;
  $("#read-as").textContent = via;
  $("#fix-btn").innerHTML = rd.path === "typed" ? `<span lang="hi">नंबर बदलिए</span>` : `<span lang="hi">नंबर ग़लत हैं? ठीक कीजिए</span>`;
  $("#fix-btn").hidden = false;
  $("#readings").hidden = false; $("#readings").classList.remove("pending");
  requestAnimationFrame(() => $("#readings").classList.add("show"));

  postmark(r);
  $("#forecast").hidden = false;
  renderStrip(r);
  renderFlow(r);
  renderTrail(r);
}

function nextAction(d) {
  if (d.level === "green") return { icon: "i-walk", text: `अभी वॉक पर जा सकते हैं · ${deg(d.temp_now_c)}` };
  if (d.level === "yellow") return d.walk_after_hour != null
    ? { icon: "i-sun", text: `वॉक: ${d.walk_after_hour}:00 बजे के बाद · ${deg(d.temp_at_walk_c)}` }
    : { icon: "i-rest", text: "आज बाहर वॉक मत कीजिए" };
  if (d.level === "emergency") return { icon: "i-call", text: "अभी 112 पर फ़ोन कीजिए", tel: "112" };
  if (d.follow_up === "recheck_15m") return { icon: "i-rest", text: "15 मिनट आराम, फिर दोबारा नापिए" };
  if (d.follow_up === "escalate_now") return { icon: "i-rest", text: "बैठ जाइए। परिवार को ख़बर दी जा रही है" };
  return { icon: "i-rest", text: "आज बाहर वॉक नहीं" };
}

function postmark(r) {
  const d = r.decision, pm = $("#postmark");
  const day = r.now ? new Date(r.now).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).toUpperCase() : "";
  $("#pm-top").textContent = `DHOOP · ${cityEn().toUpperCase()}`;
  $("#pm-mid").textContent = d.level === "green" ? `अभी · ${deg(d.temp_now_c)}`
    : d.level === "yellow" && d.walk_after_hour != null ? `${d.walk_after_hour}:00 · ${deg(d.temp_at_walk_c)}`
    : d.level === "emergency" ? "112" : "आज नहीं";
  $("#pm-bot").textContent = day;
  $("#card").classList.add("has-pm");
  pm.classList.remove("landed"); void pm.offsetWidth; pm.classList.add("landed");
}

// ---------- voice ----------
function showPlaying(on) {      // the button always says what a tap will do
  $("#play").classList.toggle("playing", on);
  $("#play-icon").setAttribute("href", on ? "#i-stop" : "#i-play");
  $("#play-hi").textContent = on ? "रोकिए" : "सुनिए";
  $("#play-en").textContent = on ? "Stop" : "Hear it in Hindi";
}
function resetVoice() {
  const a = $("#audio"); a.pause(); a.removeAttribute("src"); $("#voice").hidden = true;
  $("#play").disabled = true; showPlaying(false);
  $("#voice-state").textContent = "";
}
function playAudio(r) {
  const a = $("#audio");
  if (!r.audio_b64) {
    $("#voice").hidden = !r.ok; $("#play").hidden = true;
    $("#voice-state").textContent = r.ok ? "इस बार आवाज़ नहीं बन पाई। ऊपर लिखा हुआ पढ़िए।" : "";
    return;
  }
  $("#voice").hidden = false; $("#play").hidden = false;
  a.src = "data:audio/mpeg;base64," + r.audio_b64;
  $("#play").disabled = false;
  a.play().catch(() => { $("#voice-state").textContent = "सुनने के लिए बटन दबाइए।"; });
}
$("#play").addEventListener("click", () => {
  const a = $("#audio");
  if (!a.src) return;
  if (!a.paused) { a.pause(); $("#voice-state").textContent = "रुक गई। शुरू से सुनने के लिए बटन दबाइए।"; return; }
  a.currentTime = 0;
  a.play().catch(() => { $("#voice-state").textContent = "आवाज़ नहीं चल पाई। ऊपर लिखा हुआ पढ़िए।"; });
});
$("#audio").addEventListener("play", () => { showPlaying(true); $("#voice-state").textContent = "बोल रही हूँ…"; });
["pause", "ended"].forEach(ev => $("#audio").addEventListener(ev, () => { showPlaying(false); if (ev === "ended") $("#voice-state").textContent = "दोबारा सुनने के लिए बटन दबाइए।"; }));
$("#audio").addEventListener("error", () => { if ($("#audio").getAttribute("src")) { $("#play").hidden = true; $("#voice-state").textContent = "आवाज़ नहीं चल पाई। ऊपर लिखा हुआ पढ़िए।"; } });

// ---------- the morning strip: one honest scale ----------
function renderStrip(r) {
  const d = r.decision, fc = (r.forecast || []).filter(h => h.hour >= FIRST && h.hour <= LAST);
  const strip = $("#strip");
  if (!fc.length) {
    strip.innerHTML = `<p class="note" lang="hi">अभी मौसम का डेटा नहीं मिला, इसलिए वॉक का समय नहीं बताया। <span lang="en">Forecast unavailable: no walk time is given.</span></p>`;
    return;
  }
  $("#strip-note").textContent = `${cityEn()} · today's real forecast · Open-Meteo`;
  const W = Math.round(Math.max(320, Math.min(640, strip.clientWidth || 640))), narrow = W < 480, H = narrow ? 262 : 230, L = 36, R = 10, T = narrow ? 58 : 44, B = 34;
  const temps = fc.map(h => h.temp_c);
  let lo = Math.floor(Math.min(...temps)) - 1, hi = Math.ceil(Math.max(...temps)) + 1;
  const step = hi - lo > 12 ? 4 : 2;
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const PAD = 18, x = h => L + PAD + ((h - FIRST) / (LAST - FIRST)) * (W - L - R - 2 * PAD);
  const y = c => T + (1 - (c - lo) / (hi - lo)) * (H - T - B);
  const closed = d.level === "red" || d.level === "emergency" || (d.level === "yellow" && d.walk_after_hour == null);
  const walkH = d.level === "green" ? SIM_HOUR : d.walk_after_hour;
  const usual = fc.find(h => h.hour === SIM_HOUR);
  const pts = fc.map(h => `${x(h.hour).toFixed(1)},${y(h.temp_c).toFixed(1)}`);
  let g = `<defs><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="rgba(168,35,27,.06)"/><line x1="0" y1="0" x2="0" y2="8" stroke="rgba(168,35,27,.32)" stroke-width="2"/></pattern></defs>`;
  g += `<g class="grid">`;
  for (let c = lo; c <= hi; c += step) g += `<line x1="${L}" x2="${W - R}" y1="${y(c)}" y2="${y(c)}"/><text class="tick" x="${L - 8}" y="${y(c) + 4}" text-anchor="end">${c}°</text>`;
  g += `</g>`;
  if (closed) g += `<rect class="closed" x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}"/><text class="lab lab-closed" x="${W - R}" y="${T - 10}" text-anchor="end">आज बाहर वॉक नहीं · no walk today</text>`;
  else if (walkH != null) g += `<rect class="window" x="${x(walkH)}" y="${T}" width="${W - R - x(walkH)}" height="${H - T - B}"/>`;
  g += `<polygon class="area" points="${x(FIRST)},${H - B} ${pts.join(" ")} ${x(fc.at(-1).hour)},${H - B}"/>`;
  g += `<polyline class="line" points="${pts.join(" ")}"/>`;
  fc.forEach(h => {
    g += `<circle class="dot" cx="${x(h.hour)}" cy="${y(h.temp_c)}" r="3.6"/>`;
    const mk = h.hour === SIM_HOUR || (!closed && h.hour === walkH);
    g += `<text class="temp" x="${x(h.hour) + (mk ? 7 : 0)}" y="${y(h.temp_c) + (mk ? 16 : -9)}" text-anchor="${mk ? "start" : "middle"}">${h.temp_c.toFixed(1)}</text>`;
    g += `<text class="hr" x="${x(h.hour)}" y="${H - B + 20}" text-anchor="middle">${h.hour > 12 ? h.hour - 12 : h.hour}${W < 480 ? "" : h.hour < 12 ? " am" : " pm"}</text>`;
  });
  if (usual) {
    g += `<line class="m-usual" x1="${x(SIM_HOUR)}" x2="${x(SIM_HOUR)}" y1="${T - 4}" y2="${H - B}"/>`;
    const roomRight = closed || walkH == null || walkH === SIM_HOUR || walkH - SIM_HOUR >= 2;
    g += `<text class="lab lab-usual" x="${x(SIM_HOUR) + (roomRight || narrow ? 6 : -6)}" y="${T - (narrow ? 26 : 10)}" text-anchor="${roomRight || narrow ? "start" : "end"}">${walkH === SIM_HOUR && !closed ? "अभी · " : "रोज़ · "}6:00 · ${deg(usual.temp_c)}</text>`;
  }
  if (!closed && walkH != null && walkH !== SIM_HOUR) {
    g += `<line class="m-walk" x1="${x(walkH)}" x2="${x(walkH)}" y1="${T - 4}" y2="${H - B}"/>`;
    const flip = x(walkH) > W * 0.62;
    g += `<text class="lab lab-walk" x="${x(walkH) + (flip ? -6 : 6)}" y="${T - 10}" text-anchor="${flip ? "end" : "start"}">वॉक · ${walkH}:00 · ${deg(d.temp_at_walk_c)}</text>`;
  }
  const rows = fc.map(h => `<tr><th scope="row">${h.hour}:00</th><td>${h.temp_c.toFixed(1)} °C</td></tr>`).join("");
  const sum = closed ? "No outdoor walk today." : walkH === SIM_HOUR ? `Walk at the usual 6:00, ${deg(usual?.temp_c)}.` : `Usual walk 6:00 at ${deg(usual?.temp_c)}; suggested after ${walkH}:00 at ${deg(d.temp_at_walk_c)}.`;
  strip.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Hourly temperature, ${FIRST} AM to 1 PM. ${sum}">${g}</svg>
    <table class="sr-only"><caption>Hourly temperature, ${esc(cityEn())}</caption>${rows}</table>`;
  const line = $(".line", strip);
  if (line) { line.style.setProperty("--len", Math.ceil(line.getTotalLength())); strip.classList.remove("drawn"); void strip.offsetWidth; strip.classList.add("drawn"); }

  if (d.level === "yellow" && walkH > SIM_HOUR && usual && d.temp_at_walk_c != null) {
    const gain = d.temp_at_walk_c - usual.temp_c;
    $("#gain").innerHTML = `वॉक 6:00 (${deg(usual.temp_c)}) से ${walkH}:00 (${deg(d.temp_at_walk_c)}) पर: <b>+${gain.toFixed(1)}°C</b> गरम <span class="en" lang="en">warmer walk</span>`;
  } else if (closed) {
    $("#gain").textContent = "आज बाहर वॉक नहीं। मौसम कुछ भी हो।";
  } else {
    $("#gain").textContent = "रोज़ के समय पर ही वॉक का मौसम ठीक है।";
  }
}

// ---------- the AWS flow (judges) ----------
const FLOW_ORDER = ["Amazon Bedrock", "Amazon Rekognition", "Open-Meteo (not AWS)", "AWS Lambda", "Amazon Polly", "AWS Step Functions", "Amazon DynamoDB"];
function resetFlow() { $$("#flow li").forEach(li => li.classList.remove("lit", "idle")); }
function renderFlow(r) {
  const trail = r.trail || [];
  const find = name => trail.find(s => s.service === name);
  const set = (id, text) => { const el = $(id); if (el) el.innerHTML = text; };
  const bed = find("Amazon Bedrock"), rek = find("Amazon Rekognition"), met = find("Open-Meteo (not AWS)"), lam = find("AWS Lambda"), pol = find("Amazon Polly"), sfn = find("AWS Step Functions");
  const lit = new Set(["Amazon DynamoDB"]), skip = new Set();
  if (bed) { lit.add("Amazon Bedrock"); set("#f-bedrock", [bed.model_id && `<code>${esc(bed.model_id)}</code>`, bed.reads > 1 && `read ${bed.reads} times, must match`, bed.latency_ms != null && `${bed.latency_ms} ms`, bed.ok === false && `not read: ${esc(problemText(bed.problem))}`].filter(Boolean).join(" · ")); }
  else { skip.add("Amazon Bedrock"); set("#f-bedrock", r.reading?.path === "typed" ? "skipped: the numbers were typed" : "not used"); }
  if (rek) { lit.add("Amazon Rekognition"); set("#f-rekognition", [rek.latency_ms != null && `${rek.latency_ms} ms`, rek.ok === false && `not used: ${esc(problemText(rek.problem))}`].filter(Boolean).join(" · ") || "ran"); }
  else { skip.add("Amazon Rekognition"); set("#f-rekognition", "not needed this time"); }
  if (met) { lit.add("Open-Meteo (not AWS)"); set("#f-meteo", met.ok === false ? `<span class="err">unavailable</span>` : `${met.latency_ms} ms`); }
  if (lam) { lit.add("AWS Lambda"); set("#f-lambda", `<code>${esc(lam.rule)}</code> → ${esc(lam.level)}`); }
  if (pol) { lit.add("Amazon Polly"); set("#f-polly", pol.error ? `<span class="err">${esc(String(pol.error).split(":")[0])}</span>` : `${esc(pol.voice || "")}${pol.latency_ms != null ? " · " + pol.latency_ms + " ms" : ""}`); }
  if (sfn) { lit.add("AWS Step Functions"); set("#f-sfn", `run <code>${esc(sfn.execution)}</code> started`); }
  else { skip.add("AWS Step Functions"); set("#f-sfn", "not needed for this answer"); }
  const lis = $$("#flow li");
  lis.forEach(li => { if (skip.has(li.dataset.svc)) li.classList.add("idle"); });
  const order = FLOW_ORDER.filter(n => lit.has(n));
  order.forEach((n, i) => setTimeout(() => lis.find(li => li.dataset.svc === n)?.classList.add("lit"), reduceMotion ? 0 : 140 * i));
}

function renderTrail(r) {
  $("#trail").innerHTML = (r.trail || []).map(s => {
    const bits = [s.model_id && `<code>${esc(s.model_id)}</code>`, s.latency_ms != null && `${s.latency_ms} ms`,
      s.confidence != null && `model's own confidence ${Math.round(s.confidence * 100)}% (not a measured accuracy)`, s.rule && `<code>${esc(s.rule)}</code> → ${esc(s.level)}`,
      s.voice && esc(s.voice), s.execution && `<code>${esc(s.execution)}</code>`, s.error && `<span class="err">${esc(String(s.error).split(":")[0])}</span>`,
      s.ok === false && !s.error && `not read: ${esc(problemText(s.problem))}`].filter(Boolean).join(" · ");
    return `<li><b>${esc(s.service)}</b> ${esc(s.verb)}${bits ? " · " + bits : ""}</li>`;
  }).join("");
  const rc = r.decision?.rules_checked;
  $("#rules").textContent = rc ? `Rules checked in order: ${rc.join(" → ")}. AI reads; code decides.` : "";
}

// ---------- the family loop: a real Step Functions run ----------
const STEP = {
  Route: ["रन शुरू हुआ", "Run started"],
  RestBeforeRecheck: ["आराम", "Rest · demo 20 s, real 15 min"],
  AskForRecheck: ["दोबारा नापने को कहा", "Asked him to re-check · waiting for him"],
  StillOutOfRange: ["दोबारा की रीडिंग जाँची", "Re-check compared with the rules"],
  Settled: ["BP कम हुआ, किसी को अलर्ट नहीं", "Calmer: nobody alerted"],
  AlertFamily: ["परिवार को अलर्ट", "Family alerted · waiting for a tap"],
  CountAlert: ["फिर से अलर्ट", "No tap yet: alerted again (max 4)"],
  FamilyResponded: ["परिवार ने बटन दबाया", "Family tapped 'I called'"],
  NoAnswer: ["किसी ने जवाब नहीं दिया", "No answer after 4 alerts"],
  Done: ["रन पूरा", "Run finished"],
};
const PLAN = ["Route", "RestBeforeRecheck", "AskForRecheck", "StillOutOfRange", "AlertFamily", "FamilyResponded", "Done"];
const PLAN_NOW = ["Route", "AlertFamily", "FamilyResponded", "Done"];
const hhmmss = iso => { try { return new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }); } catch (e) { return ""; } };

// When the run needs a tap that is off screen, a bar at the bottom says so and takes you there.
let pullTo = null, pullSees = null;
function pull(target, hi, en, act) {
  if (target === pullTo) return;
  pullSees?.disconnect(); pullSees = null; pullTo = target;
  const bar = $("#pull");
  bar.hidden = true;
  if (!target) return;
  $("#pull-hi").textContent = hi; $("#pull-en").textContent = en;
  bar.classList.toggle("act", !!act);
  pullSees = new IntersectionObserver(([e]) => { bar.hidden = e.isIntersecting && e.intersectionRatio >= .6; }, { threshold: [0, .6, 1] });
  pullSees.observe(target);
}
$("#pull-btn").addEventListener("click", () => {
  if (!pullTo) return;
  pullTo.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
  pullTo.querySelector("button")?.focus({ preventScroll: true });
});

function showEscError(msg) { const el = $("#esc-done"); el.hidden = false; el.className = "esc-done bad"; el.textContent = msg; }

function startDemo(id, level) {
  const box = $("#escalate");
  box.hidden = false; $("#recheck").hidden = true; $("#phone").hidden = true; $("#esc-done").hidden = true;
  $("#states").innerHTML = "";
  let failures = 0;
  const poll = async () => {
    let s;
    try { s = await api(`/api/demo/${id}`); failures = 0; }
    catch (e) { if (++failures >= 4) { clearInterval(demoTimer); showEscError("Lost contact with the run. Status unknown, so nothing is shown as done."); } return; }
    const steps = s.steps || [], names = steps.map(x => x.state);
    const finished = names.some(n => n.startsWith("Execution"));
    let plan = [...(level === "emergency" || level === "red" && !names.includes("RestBeforeRecheck") && names.includes("AlertFamily") ? PLAN_NOW : PLAN)];
    if (names.includes("Settled")) plan = plan.slice(0, plan.indexOf("StillOutOfRange") + 1).concat(["Settled", "Done"]);
    if (names.includes("NoAnswer")) plan = plan.filter(n => n !== "FamilyResponded").concat([]).map(n => n === "Done" ? "NoAnswer" : n).concat(["Done"]);
    const seen = steps.filter(x => STEP[x.state]);
    const lastSeen = seen.at(-1)?.state;
    const rows = seen.map((x, i) => {
      const isNow = !finished && i === seen.length - 1;
      const cls = x.state === "NoAnswer" ? "fail" : isNow ? "now" : "done";
      const label = x.state === "CountAlert" ? [STEP.CountAlert[0], `${STEP.CountAlert[1]}`] : STEP[x.state];
      return `<li class="${cls}"><span class="pip">${cls === "done" ? icon("i-check") : ""}</span><b lang="hi">${label[0]}</b><span lang="en">${label[1]}</span> · <time datetime="${esc(x.at)}">${hhmmss(x.at)}</time></li>`;
    });
    const after = plan.slice(lastSeen ? Math.max(plan.indexOf(lastSeen), plan.indexOf(lastSeen === "CountAlert" ? "AlertFamily" : lastSeen)) + 1 : 0);
    if (!finished) after.forEach(n => rows.push(`<li class="todo"><span class="pip"></span><b lang="hi">${STEP[n][0]}</b><span lang="en">${STEP[n][1]}</span></li>`));
    $("#states").innerHTML = rows.join("");
    $("#recheck").hidden = s.state !== "waiting_recheck";
    $("#phone").hidden = s.state !== "family_alerted";
    if (s.family_text && $("#phone-text").dataset.raw !== s.family_text) {     // the alert the server really wrote
      const [head, ...rest] = s.family_text.split("\n\n");
      $("#phone-text").dataset.raw = s.family_text;
      $("#phone-text").innerHTML = `<b>${esc(head)}</b>\n${callable(rest.join("\n\n"))}`;
    }
    if (s.state === "waiting_recheck") pull($("#recheck"), "अब दोबारा BP भेजिए", "Dhoop is waiting for the re-check", true);
    else if (s.state === "family_alerted") pull($("#phone"), "बेटे के फ़ोन पर अलर्ट पहुँचा", "See the alert on the son's phone", true);
    else if (!finished && s.state === "started") pull($("#esc-h"), "धूप आगे क्या कर रही है, देखिए", level === "red" ? "Live run: rest 20 s, then a re-check" : "Live run: alerting the family");
    if (["acked", "settled", "no_answer"].includes(s.state) || finished) {
      clearInterval(demoTimer);
      pull(null);
      $("#phone").hidden = true; $("#recheck").hidden = true;
      const el = $("#esc-done"); el.hidden = false;
      const n = seen.length;
      if (s.state === "settled" || names.includes("Settled")) { el.className = "esc-done ok"; el.textContent = `दोबारा BP कम था, किसी को अलर्ट नहीं गया। The re-check was calmer, so nobody was alerted. Run ${s.execution || ""} finished after ${n} states.`; }
      else if (names.includes("NoAnswer") || s.state === "no_answer") { el.className = "esc-done bad"; el.textContent = `4 अलर्ट के बाद भी किसी ने बटन नहीं दबाया। No one tapped after 4 alerts; the run ended unresolved.`; }
      else if (names.includes("FamilyResponded") || s.state === "acked") { el.className = "esc-done ok"; el.textContent = `परिवार ने बटन दबाया: "मैंने कॉल कर लिया"। Family tapped 'I called' (that means someone says they called, not that he is fine). Run ${s.execution || ""} finished after ${n} states.`; }
      else { el.className = "esc-done"; el.textContent = `Run ${s.execution || ""} ended (${esc(names.at(-1) || "")}).`; }
    }
  };
  poll();
  demoTimer = setInterval(poll, 2000);
  $$("#recheck [data-re]").forEach(b => { b.onclick = async () => {
    b.disabled = true;
    try {
      const r = await api(`/api/demo/${id}/recheck`, { typed: b.dataset.re.split(",").map(Number), city: $("#city").value, sim_hour: SIM_HOUR });
      lastResult = r; render(r); playAudio(r);
    } catch (e) { showEscError(e.en || e.message); } finally { b.disabled = false; }
  }; });
  $("#ack").onclick = async () => {
    const a = $("#ack"); a.disabled = true; a.setAttribute("aria-busy", "true");
    try { await api(`/api/demo/${id}/ack`, {}); } catch (e) { showEscError(`The tap did not reach the run: ${e.en || e.message}. It will keep alerting.`); }
    a.disabled = false; a.removeAttribute("aria-busy");
  };
}

// ---------- real mornings ----------
const BP_LEVEL = {
  below_limit: ["सीमा के अंदर", "below Dhoop's 160/100 limit"], high: ["ज़्यादा", "high: 160/100 or above"],
  very_high: ["बहुत ज़्यादा", "very high: 180/110 or above"], low: ["कम", "low"],
};
const ADVICE = {
  green: ["अभी जाइए", "walk now"], yellow: ["धूप का इंतज़ार कीजिए", "wait for the sun"],
  red: ["आराम कीजिए, वॉक नहीं", "rest, no walk"], emergency: ["112", "call 112"],
};
function showFirstMorning(f) {      // only ever real: the server sends it for a pilot elder who said yes
  $("#first").hidden = !f;
  if (!f) return;
  const t = c => `${Number(c).toFixed(1)} °C`, clock = h => `${h % 12 || 12}:00 ${h < 12 ? "AM" : "PM"}`;
  const day = new Date(`${f.date}T12:00:00+05:30`).toLocaleDateString("en-IN", { day: "numeric", month: "long", timeZone: "Asia/Kolkata" });
  const [h, m] = f.time.split(":").map(Number);
  const moved = f.warmer_c != null, adv = f.level === "yellow" && f.walk_after_hour == null ? ["आज बाहर वॉक नहीं", "no outdoor walk today"] : ADVICE[f.level];
  const rows = [
    ["समय", "Time", `${day}, ${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`, f.from_photo ? "BP read from his photo" : "he typed the numbers"],
    ["बीपी", "BP level", ...BP_LEVEL[f.bp_level]],
    ["सलाह", "Advice", ...adv],
    ["कितना गरम", "Warmer", moved ? `+${f.warmer_c.toFixed(1)} °C` : "–", moved ? "at the suggested hour" : "the walk was not moved"],
    ["इंतज़ार किया?", "Did he wait?", f.waited === true ? "हाँ" : f.waited === false ? "नहीं" : "–", f.waited === true ? "yes, he says he went after the sun was out" : f.waited === false ? "no, he says he didn't" : moved ? "he hasn't said yet" : "not asked"],
  ];
  $("#first-dl").innerHTML = rows.map(([hi, en, v, sub]) => `<div><dt><span lang="hi">${hi}</span> <small lang="en">${en}</small></dt><dd>${esc(v)}<small lang="en">${esc(sub)}</small></dd></div>`).join("");
  const line = $("#first-line");
  line.hidden = !moved;
  if (moved) line.innerHTML = `Usual walk ${clock(f.usual_hour)}, ${t(f.temp_usual_c)} → ${f.waited === true ? "he says he waited, and went after" : "told to wait until"} ${clock(f.walk_after_hour)}, <b>${t(f.temp_walk_c)}</b>`;
}

async function loadStats() {
  let s = null;
  try { s = await api("/api/stats"); } catch (e) { /* the table below still says what is real */ }
  const n = k => Number(s?.[k] || 0);
  showFirstMorning(s?.first_morning);
  if (n("mornings")) $("#stage").textContent = `Pilot mornings so far: ${n("mornings")}.`;
  $("#stats").hidden = !n("mornings");
  if (!n("mornings")) {
    $("#stats-note").textContent = s ? "" : "Could not load the live pilot numbers right now.";
    return;
  }
  const tiles = [
    [n("elders_onboarded"), "बुज़ुर्ग जुड़े", "elders using it"],
    [n("mornings"), "असली सुबहें", "real mornings"],
    [n("readings"), "रीडिंग", "readings"],
    [n("level_yellow"), "धूप का इंतज़ार", "told to wait for the sun"],
    [n("level_red") + n("level_emergency"), "आराम / 112", "told to rest or call 112"],
    [n("family_alerts"), "परिवार को अलर्ट", "family alerts"],
    [n("family_acks"), "'मैंने कॉल कर लिया'", "family taps"],
    [n("warmer_walks_n") ? `+${(n("warmer_walks_sum_c") / n("warmer_walks_n")).toFixed(1)}°C` : "–", "औसतन गरम वॉक", "warmer walks, on average"],
  ];
  $("#stats").innerHTML = tiles.map(([v, h, e]) => `<div class="stat"><b>${esc(v)}</b><span lang="hi">${h}</span> <span lang="en">· ${e}</span></div>`).join("");
  $("#stats-note").textContent = `Early pilot, live from the Telegram bot: consenting elders who joined by a team link. Not counted: demo checks on this page, and ${n("visitors")} other people who tried the bot.`;
}

init();
