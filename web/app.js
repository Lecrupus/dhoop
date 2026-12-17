// Dhoop judge page. Vanilla JS, no build step. Same API the bot's code runs behind.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const SIM_HOUR = 6, FIRST = 5, LAST = 13;
let lang = "en", lastResult = null, demoTimer = null;

// ---------- language ----------
function applyLang() {
  document.documentElement.lang = lang === "hi" ? "hi" : "en";
  $$("[data-en]").forEach(el => { el.textContent = el.dataset[lang]; });
  $("#lang").setAttribute("aria-pressed", String(lang === "hi"));
}
$("#lang").addEventListener("click", () => { lang = lang === "en" ? "hi" : "en"; applyLang(); if (lastResult) render(lastResult); });
const t = (en, hi) => (lang === "hi" ? hi : en);

// ---------- api ----------
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await r.json().catch(() => ({ error: "Bad response" }));
  if (!r.ok && !data.ok) throw new Error(data.error || `HTTP ${r.status}`);
  return data;
}

// ---------- inputs ----------
async function init() {
  applyLang();
  try {
    const cfg = await api("/api/config");
    $("#city").innerHTML = Object.entries(cfg.cities).map(([k, v]) => `<option value="${k}">${v} · ${k[0].toUpperCase() + k.slice(1)}</option>`).join("");
    $("#foot-meta").textContent = `Region ${cfg.region} · Reader: Amazon Bedrock ${cfg.models.filter(Boolean).join(" → ")} → Rekognition · Voice: Polly ${cfg.voice.VoiceId} · Version ${cfg.version} · Weather: Open-Meteo.com (CC BY 4.0) · Team DweepLakhsa`;
  } catch (e) { $("#city").innerHTML = '<option value="patna">पटना · Patna</option>'; }
  loadStats();
}

$$(".sample").forEach(b => b.addEventListener("click", () => {
  $$(".sample").forEach(x => x.setAttribute("aria-pressed", "false"));
  b.setAttribute("aria-pressed", "true");
  check({ typed: b.dataset.typed.split(",").map(Number) }, b);
}));
$("#typed-form").addEventListener("submit", e => {
  e.preventDefault();
  const f = new FormData(e.target);
  check({ typed: [f.get("s"), f.get("d"), f.get("p") || null].map(v => (v ? Number(v) : null)) }, e.submitter);
});
$("#photo").addEventListener("change", async e => {
  const file = e.target.files[0];
  if (!file) return;
  check({ image_b64: await shrink(file) }, $(".upload"));
});

function shrink(file, max = 1280) {   // keep uploads small: resize to <=1280 px JPEG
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
    img.src = URL.createObjectURL(file);
  });
}

async function check(input, btn) {
  clearInterval(demoTimer);
  $("#escalate").hidden = true;
  const res = $("#result");
  res.hidden = false;
  $("#card").dataset.level = "";
  $("#card-title").textContent = t("Reading…", "पढ़ रही हूँ…");
  $("#card-hi").textContent = ""; $("#card-en").textContent = ""; $("#strip").innerHTML = "";
  $("#card").classList.add("loading");
  if (btn) btn.disabled = true;
  res.scrollIntoView({ block: "start" });
  try {
    const body = { ...input, city: $("#city").value, sim_hour: SIM_HOUR, symptoms: $("#chest").checked ? ["chest_pain"] : [] };
    const r = await api("/api/try", body);
    lastResult = r;
    render(r);
    if (r.audio_b64) { $("#audio").src = "data:audio/mpeg;base64," + r.audio_b64; $("#audio").play().catch(() => {}); }
    if (r.demo_id) startDemo(r.demo_id, r.decision.level);
  } catch (e) {
    $("#card").dataset.level = "unreadable";
    $("#card-title").textContent = t("Couldn't check", "जाँच नहीं हो पाई");
    $("#card-en").innerHTML = `<span class="err">${e.message}</span>`;
  } finally {
    $("#card").classList.remove("loading");
    if (btn) btn.disabled = false;
  }
}

// ---------- render ----------
function render(r) {
  if (!r.ok) {
    $("#card").dataset.level = "unreadable";
    $("#card-title").textContent = "📷 " + t("Please send a new photo", "नई फ़ोटो भेजिए");
    $("#card-hi").textContent = r.retake_hi || "";
    $("#card-en").textContent = t(`The reader wasn't sure (${r.problem}). Nothing is guessed.`, `पक्का नहीं पढ़ पाई (${r.problem})। कुछ भी अंदाज़े से नहीं।`);
    renderTrail(r);
    return;
  }
  const d = r.decision, rd = r.reading;
  $("#card").dataset.level = d.level;
  $("#card-title").textContent = d.title_hi;
  $("#card-hi").textContent = d.card_hi;
  $("#card-en").textContent = `${d.title_en}. ${d.detail_en}`;
  const via = { bedrock: "Amazon Bedrock · " + rd.model_id, rekognition: "Amazon Rekognition (fallback)", typed: t("typed numbers", "लिखे हुए नंबर") }[rd.path] || rd.path;
  $("#read-as").textContent = `${t("Read", "पढ़ा")}: ${rd.systolic}/${rd.diastolic}${rd.pulse ? " · " + rd.pulse : ""} · ${via}` +
    (rd.path !== "typed" ? ` · ${Math.round(rd.confidence * 100)}%` : "");
  renderStrip(r);
  renderTrail(r);
}

function tempColor(c) {   // fog grey (cold) -> saffron (warm)
  const k = Math.max(0, Math.min(1, (c - 7) / 13));
  const a = [185, 195, 204], b = [232, 144, 42];
  return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",")})`;
}

function renderStrip(r) {
  const d = r.decision, fc = (r.forecast || []).filter(h => h.hour >= FIRST && h.hour <= LAST);
  const strip = $("#strip");
  if (!fc.length) {
    strip.innerHTML = `<p class="hint">${t("No forecast right now, so no walk time is given.", "अभी मौसम का डेटा नहीं, इसलिए समय नहीं बताया।")}</p>`;
    $("#strip-note").textContent = ""; $("#gain").textContent = "";
    return;
  }
  const closed = d.level === "red" || d.level === "emergency" || (d.level === "yellow" && d.walk_after_hour == null);
  strip.innerHTML = fc.map(h => {
    const pct = Math.max(8, Math.min(100, ((h.temp_c - 2) / 22) * 100));
    const inWindow = !closed && d.walk_after_hour != null && h.hour >= d.walk_after_hour;
    const flags = (h.hour === SIM_HOUR ? `<span class="flag usual">${t("usual", "रोज़")}</span>` : "") +
      (!closed && h.hour === d.walk_after_hour && h.hour !== SIM_HOUR ? `<span class="flag go">☀ ${t("walk", "वॉक")}</span>` : "") +
      (!closed && h.hour === d.walk_after_hour && h.hour === SIM_HOUR ? `<span class="flag go">${t("walk now", "अभी")}</span>` : "");
    return `<div class="hour${inWindow ? " window" : ""}${closed ? " closed" : ""}">${flags}
      <span class="t">${Math.round(h.temp_c)}°</span>
      <div class="bar" style="height:${pct}%;background:${tempColor(h.temp_c)}"></div>
      <span class="h">${h.hour > 12 ? h.hour - 12 : h.hour}${h.hour < 12 ? "am" : "pm"}</span></div>`;
  }).join("");
  $("#strip-note").textContent = t(`${$("#city").selectedOptions[0]?.textContent.split(" · ")[1] || ""}, today's real forecast`, "आज का असली मौसम");
  const usual = fc.find(h => h.hour === SIM_HOUR);
  if (d.level === "yellow" && d.walk_after_hour > SIM_HOUR && usual && d.temp_at_walk_c != null) {
    const gain = d.temp_at_walk_c - usual.temp_c;
    $("#gain").innerHTML = t(`His walk moves from 6 am (${Math.round(usual.temp_c)}°) to ${d.walk_after_hour} am (${Math.round(d.temp_at_walk_c)}°): <b>+${gain.toFixed(1)}°C</b> warmer.`,
      `वॉक सुबह 6 (${Math.round(usual.temp_c)}°) से ${d.walk_after_hour} बजे (${Math.round(d.temp_at_walk_c)}°) पर: <b>+${gain.toFixed(1)}°C</b> गरम।`);
  } else if (closed) {
    $("#gain").textContent = t("No outdoor walk today.", "आज बाहर वॉक नहीं।");
  } else {
    $("#gain").textContent = t("Warm enough to walk at his usual time.", "रोज़ के समय पर ही वॉक ठीक।");
  }
}

function renderTrail(r) {
  $("#trail").innerHTML = (r.trail || []).map(s => {
    const bits = [s.model_id && `<code>${s.model_id}</code>`, s.latency_ms != null && `${s.latency_ms} ms`,
      s.confidence != null && `confidence ${Math.round(s.confidence * 100)}%`, s.rule && `<code>${s.rule}</code> → ${s.level}`,
      s.voice, s.execution && `<code>${s.execution}</code>`, s.error && `<span class="err">${s.error.split(":")[0]}</span>`,
      s.ok === false && !s.error && `not confident: ${s.problem || ""}`].filter(Boolean).join(" · ");
    return `<li><b>${s.service}</b> ${s.verb}${bits ? " · " + bits : ""}</li>`;
  }).join("");
  const rc = r.decision?.rules_checked;
  $("#rules").textContent = rc ? t("Rules checked in order: ", "जाँचे गए नियम: ") + rc.join(" → ") + t(". AI reads; code decides.", "। AI पढ़ता है; फ़ैसला कोड करता है।") : "";
}

// ---------- live escalation ----------
const STATES = ["Route", "RestBeforeRecheck", "AskForRecheck", "StillOutOfRange", "AlertFamily", "CountAlert", "FamilyResponded", "Done"];
const STATE_LABEL = {
  Route: ["Start", "शुरू"], RestBeforeRecheck: ["Rest", "आराम"], AskForRecheck: ["Ask for re-check · waits", "दोबारा नापें · इंतज़ार"],
  StillOutOfRange: ["Still high?", "अब भी ज़्यादा?"], Settled: ["Calmer", "कम हुआ"], AlertFamily: ["Alert family · waits", "परिवार को अलर्ट · इंतज़ार"],
  CountAlert: ["Alert again", "फिर अलर्ट"], FamilyResponded: ["Family called", "परिवार ने फ़ोन किया"], NoAnswer: ["No answer", "जवाब नहीं"], Done: ["Done", "पूरा"],
};

function showEscError(msg) {
  const el = $("#esc-done");
  el.hidden = false;
  el.innerHTML = `<span class="err">${msg}</span>`;
}

function startDemo(id, level) {
  const box = $("#escalate");
  box.hidden = false; $("#recheck").hidden = true; $("#phone").hidden = true; $("#esc-done").hidden = true;
  $("#states").innerHTML = "";
  const poll = async () => {
    let s;
    try { s = await api(`/api/demo/${id}`); } catch (e) { return; }
    const seen = s.steps.map(x => x.state);
    const shown = (level === "emergency" ? ["Route", "AlertFamily", "FamilyResponded", "Done"] : STATES)
      .filter(n => n !== "CountAlert" || seen.includes("CountAlert"));
    if (seen.includes("Settled")) shown.splice(shown.indexOf("AlertFamily"), 99, "Settled", "Done");
    const last = seen.filter(n => n !== "ExecutionSucceeded").at(-1);
    $("#states").innerHTML = shown.map(n => `<li class="${n === last && !seen.includes("ExecutionSucceeded") ? "now" : seen.includes(n) ? "done" : ""}">${STATE_LABEL[n][lang === "hi" ? 1 : 0]}</li>`).join("");
    $("#recheck").hidden = s.state !== "waiting_recheck";
    $("#phone").hidden = s.state !== "family_alerted";
    $("#phone-bp").textContent = s.reading;
    if (["acked", "settled", "no_answer"].includes(s.state) || seen.includes("ExecutionSucceeded")) {
      clearInterval(demoTimer);
      $("#phone").hidden = true;
      $("#esc-done").hidden = false;
      $("#esc-done").textContent = s.state === "settled"
        ? t("The re-check was calmer, so no one was alerted. Step Functions run finished.", "दोबारा BP कम था, किसी को अलर्ट नहीं। रन पूरा।")
        : t(`Family confirmed the call. Step Functions run ${s.execution} finished after ${seen.filter(x => x !== "ExecutionSucceeded").length} states.`, `परिवार ने फ़ोन किया। रन पूरा: ${seen.length} स्टेप।`);
    }
  };
  poll();
  demoTimer = setInterval(poll, 2000);
  $$("#recheck [data-re]").forEach(b => { b.onclick = async () => {
    b.disabled = true;
    try { const r = await api(`/api/demo/${id}/recheck`, { typed: b.dataset.re.split(",").map(Number), city: $("#city").value, sim_hour: SIM_HOUR });
      lastResult = r; render(r);
      if (r.audio_b64) { $("#audio").src = "data:audio/mpeg;base64," + r.audio_b64; $("#audio").play().catch(() => {}); }
    } catch (e) { showEscError(e.message); } finally { b.disabled = false; }
  }; });
  $("#ack").onclick = async () => { $("#ack").disabled = true; try { await api(`/api/demo/${id}/ack`, {}); } catch (e) { showEscError(e.message); } $("#ack").disabled = false; };
}

$("#play").addEventListener("click", () => { const a = $("#audio"); if (a.src) { a.currentTime = 0; a.play(); } });

// ---------- real stats ----------
async function loadStats() {
  let s = {};
  try { s = await api("/api/stats"); } catch (e) { /* show empty state */ }
  const n = k => Number(s[k] || 0);
  const tiles = [
    [n("elders_onboarded"), t("elders using it", "बुज़ुर्ग जुड़े")],
    [n("mornings"), t("real mornings", "असली सुबहें")],
    [n("readings"), t("readings", "रीडिंग")],
    [n("level_yellow"), t("told to wait for the sun", "धूप का इंतज़ार")],
    [n("level_red") + n("level_emergency"), t("told to rest", "आराम")],
    [n("warmer_walks_n") ? `+${(n("warmer_walks_sum_c") / n("warmer_walks_n")).toFixed(1)}°C` : "–", t("warmer walks, on average", "औसतन गरम वॉक")],
  ];
  $("#stats").innerHTML = tiles.map(([v, l]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
  $("#stats-note").textContent = n("readings")
    ? t("Live from the Telegram bot. Demo tries on this page are not counted.", "Telegram बॉट से सीधे। इस पेज के डेमो नहीं गिने जाते।")
    : t("No real mornings yet. The first elders start on Fri 18 Dec at about 6 AM; these numbers update live.", "अभी कोई असली सुबह नहीं। पहले बुज़ुर्ग शुक्रवार 18 दिसंबर सुबह 6 बजे से।");
}

init();
