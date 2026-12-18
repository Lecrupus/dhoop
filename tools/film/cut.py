"""Builds the Dhoop demo video. One source of truth: the EDIT list below drives the picture,
the narration, the burned-in captions, the .srt subtitles and docs/demo-script.md.

    python tools/film/cut.py      # -> clips/dhoop-demo.mp4, clips/dhoop-demo.srt, docs/demo-script.md

Inputs (git-ignored, recorded by tools/film/*): clips/W1-site-photo.mp4, clips/W2-site-escalate.mp4,
clips/TG1-photo-to-voice.webm, clips/stills/*.png (cropped AWS console), eval/photos/real-02.jpg. Needs node + playwright,
a full ffmpeg (clips/.ffpath, from imageio-ffmpeg), AWS credentials for Polly (ap-southeast-2), qrcode.

Narration is Amazon Polly (Kajal, en-IN, neural): an AI voice, disclosed on the closing frame and in
the README. The Hindi answers are Dhoop's own Polly output, recorded from the live site.
Nothing is sped up. Time cut out of a recording is labelled on screen where it happens.
"""
import base64, hashlib, io, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ROOT / "clips"
WORK = CLIPS / ".cut"
FF = (CLIPS / ".ffpath").read_text().strip() if (CLIPS / ".ffpath").exists() else "ffmpeg"
OUT = CLIPS / "dhoop-demo.mp4"
URL = "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com"
STOCK = "0xc9d9e8"

# ---------------------------------------------------------------- real numbers, read from the recordings
W1 = [json.loads(l) for l in (CLIPS / "W1-site-photo/result.json").read_text(encoding="utf-8").splitlines() if l.strip()][-1]
FC = {h["hour"]: h["temp_c"] for h in W1["forecast"]}
RD, DEC = W1["reading"], W1["decision"]
USUAL, WALK_H, WALK_T = FC[6], DEC["walk_after_hour"], DEC["temp_at_walk_c"]
GAIN = round(WALK_T - USUAL, 1)
DATE = W1["now"][:10]                       # the forecast's own date
UNIT_TESTS = 200                            # tests/unit, `python -m pytest -q` (18 Dec)


def bench(name, reader):
    """Exact readings and confident misreads for one reader, straight from the benchmark's CSV."""
    import csv
    rows = [r for r in csv.DictReader(open(ROOT / f"eval/{name}_results.csv", encoding="utf-8")) if r["reader"].startswith(reader)]
    return sum(r["exact"] == "True" for r in rows), len(rows), sum(r["ok"] == "True" and r["exact"] != "True" for r in rows)


SETS = ("synthetic", "holdout", "final")      # all three rounds, so nothing is picked
SYN_OK, SYN_N, SYN_WRONG = (sum(x) for x in zip(*(bench(n, "dhoop") for n in SETS)))
OCR_OK = sum(bench(n, "rekognition")[0] for n in SETS)
assert SYN_WRONG == 0      # the narration says so


def spoken(x):
    """10.0 -> 'ten', 12.7 -> 'twelve point seven' (Polly reads digits well; this keeps the pace natural)."""
    w = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    i, d = int(x), round((x - int(x)) * 10)
    return w[i] + (f" point {w[d]}" if d else "")

def img64(p, mime="image/jpeg"):
    return f"data:{mime};base64," + base64.b64encode(Path(p).read_bytes()).decode()

def qr64(text):
    import qrcode
    b = io.BytesIO(); qrcode.make(text, box_size=10, border=2).save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()

# ---------------------------------------------------------------- the edit
# kinds: scene (tools/film/scenes.html), site (website recording), phone (Telegram recording), console
# say: [(offset_s, text)]   hi: [(offset_s, file glob, seconds, hindi, english)]   chips: [(from, to, text)]
EDIT = [
  dict(id="hook", beat="Hook: Papa, a cold morning, a real reading", kind="scene", fit=0.3,
       criterion="Idea & Impact: one person, one winter moment, real data",
       screen=f"Papa's real BP photo; Patna 6:00 AM forecast counts to {USUAL:.1f} °C; 147/106/92 counts up; 'Should he step out now?'",
       data=lambda: dict(photo=img64(ROOT / "eval/photos/real-02.jpg"), date="18 Dec 2026" if DATE.endswith("12-18") else DATE,
                         temp6=USUAL, sys=RD["systolic"], dia=RD["diastolic"], pulse=RD["pulse"]),
       cues=dict(bpAt="L1+1.2", askAt="L1+3.6"),
       say=[(0.3, f"Six in the morning in Patna. {spoken(USUAL).capitalize()} degrees outside, and it's time for the morning walk."),
            (0, f"Papa's blood pressure monitor reads one forty-seven over one-oh-six. Should he go?")]),

  dict(id="intro", beat="Meet Dhoop", kind="scene", fit=0.4,
       criterion="Demo Video: what it is and who it's for, in one line",
       screen="Sunrise behind the Dhoop wordmark; one-line promise; Team DweepLakhsa",
       say=[(0.4, "Meet Dhoop: a Hindi-first morning companion for elders, and the families who look out for them.")]),

  dict(id="telegram", beat="Real photo to Hindi answer, on Telegram", kind="phone", src="TG1-photo-to-voice.webm",
       parts=[(3.6, 8.2, "826:900:0:380"), (14.3, 16.6, "826:900:0:620"), (23.4, 31.2, "826:900:0:620"), (35.6, 41.8, "826:900:0:620")],
       criterion="Execution + Built on AWS: a real photo read by Bedrock, answered by Polly",
       screen="Telegram (tester profile): photo pasted and sent → reading card 147/106 · 92 → 'धूप आने दीजिए' → buttons → Hindi voice note playing",
       label="Real photo · Telegram · our tester profile · demo timers",
       callouts=[(0.3, "Photo of the BP machine", "मशीन की फ़ोटो"),
                 (6.9, f"Read by Amazon Bedrock: {RD['systolic']}/{RD['diastolic']} · pulse {RD['pulse']}", "नंबर पढ़े गए"),
                 (8.6, f"Answer in Hindi: wait for the sun, walk after {WALK_H}:00 ({WALK_T:.1f}°)", "धूप आने दीजिए"),
                 (11.4, "Buttons: 'I feel unwell' · 'Numbers are wrong'", "कोई तकलीफ़ है · नंबर ग़लत हैं"),
                 (14.6, "Hindi voice note: Amazon Polly", "हिंदी में आवाज़")],
       chips=[(6.8, 9.6, "Cut: 7 s while the photo uploads and is read")],
       say=[(0.3, "Papa does just one thing. He takes a photo of the machine, and sends it on Telegram."),
            (6.9, f"Amazon Bedrock reads the numbers, and the answer comes back in Hindi. Wait for the sun: walk after {spoken(WALK_H)}.")],
       hi=[(14.5, "W1-site-photo/audio-*.mp3", 6.2, "आपका BP ऊपर का 147, नीचे का 106 है। यह ज़्यादा है। धूप आने दीजिए।",
            "Your BP is 147 over 106. That's high. Let the sun come up.")]),

  dict(id="website", beat="The same check on the website", kind="site", src="W1-site-photo.mp4",
       parts=[(3.2, 6.6), (10.6, 13.2), (25.4, 35.4)],
       criterion="Design & Usability: answer first, numbers he can fix, an honest forecast",
       screen="Live site: photo upload → readings fill (147/106/92) → answer with postmark → morning strip (usual 6:00 vs walk after 8:00)",
       chips=[(3.4, 5.4, "Cut: 4 s of reading"), (6.0, 8.2, "Cut: 12 s (voice playing, scrolling)")],
       say=[(0.3, "The same check works on our website, with no login. He can correct any number."),
            (6.1, f"The morning strip shows why: {spoken(USUAL)} degrees at six, {spoken(WALK_T)} after {spoken(WALK_H)}."),
            (0, "Warmer is not a medical all-clear: go only if you feel completely fine.")]),

  dict(id="family", beat="Family alerts: a real Step Functions run", kind="site", src="W2-site-escalate.mp4",
       parts=[(3.0, 14.4), (29.2, 38.4), (41.0, 44.6)],
       criterion="Built on AWS + Idea & Impact: the loop closes on a person, honestly worded",
       screen="Live site: 186/104 → red → timeline (Step Functions) → re-check 184/102 → son's phone mock-up → 'मैंने कॉल कर लिया' → run finished",
       chips=[(11.4, 14.6, "Cut: 15 s of the demo rest (demo 20 s, real 15 min)"), (20.6, 22.8, "Cut: 3 s before the tap")],
       say=[(0.3, "When the numbers are dangerous, Papa isn't left alone with them."),
            (0, "One eighty-six over one-oh-four: no walk. Step Functions starts a real run, waits, and asks him to measure again."),
            (0, "Still one eighty-four. So his son is alerted, up to four times, until someone taps: I called."),
            (0, "If nobody does, Papa is told to call someone himself, or one-one-two.")]),

  dict(id="broke", beat="It failed for real, so we broke it on purpose", kind="scene", fit=0.4,
       criterion="Execution: a real failure found, fixed and proven on live AWS",
       screen="Three runs: real failure 18 Dec 6:45 AM (silence) → test crash (alert in 6 s) → unreachable elder (alert in 47 s)",
       cues=dict(b1="L0+0.6", b2="L2", b3="L2+2.8"),
       say=[(0.3, "On Friday morning it failed for real: Telegram timed out, and a missed check-in died in silence."),
            (0, "So we rebuilt it, then broke it on purpose."),
            (0, "A crash: family alert sent in six seconds. An elder it can't reach: forty-seven.")]),

  dict(id="arch", beat="How AWS fits", kind="scene", fit=0.5,
       criterion="Built on AWS: each service is a verb in the story",
       screen="Animated data flow: photo → Bedrock (Rekognition backup) → Lambda rules + Open-Meteo → Polly; branch: Step Functions, EventBridge, DynamoDB",
       cues=dict(a0="L0", a1="L0+0.8", a2="L0+2.4", a3="L1", a4="L1+0.8", a5="L1+1.8", a6="L2", a7="L2+1.9", a8="L2+5", motto="L3"),
       say=[(0.3, "On Amazon Bedrock we tested five vision models, and kept the best."),
            (0, "Rules in Lambda decide, and Polly speaks Hindi."),
            (0, "Step Functions waits for people. EventBridge reminds, and restarts any run that dies. DynamoDB remembers."),
            (0, "AI reads. Rules decide. People stay in the loop.")]),

  dict(id="medical", beat="Medical feedback → changes", kind="scene", fit=0.5,
       criterion="Idea & Impact: real expert evidence and what changed because of it",
       screen="Five feedback cards: quote → risk → change (dizziness, pulse, 3-minute window, alert fatigue, OCR); a doctor's quote on the 160/100 limit → adjustable per person",
       cues=dict(m1="L0+1", m2="L0+2.2", m3="L1", m4="L1+1.6", m5="L1+3", docAt="L0+3.2", noteAt="L1+3.4"),
       say=[(0.3, "A fourth-year medical student reviewed our rules, and five things changed."),
            (0, "Dizziness alone now means: sit down, and tell the family. And when Papa replies, the silence alerts stop.")]),

  dict(id="proof", beat="It really runs: AWS consoles", kind="console",
       parts=[("sfn-events.png", 5.0, (0.04, 0.30, 0.68, 0.94)), ("cw-decisions.png", 5.2, (0.26, 0.20, 0.82, 0.76)), ("ddb-item.png", 4.2, (0.0, 0.12, 0.76, 0.88))],
       criterion="Built on AWS: real consoles, account details cropped",
       screen="AWS console stills: Step Functions events (four TaskFailed, then AlertFamily) → CloudWatch decision log (bedrock · qwen.qwen3-vl-235b-a22b · 147/106) → DynamoDB item of the same reading",
       chips=[(0, 10.2, "Real AWS console · stills, slow zoom · account details cropped"), (10.2, 14.4, "Real AWS console · saved Fri 00:02, when Nova Lite was still the reader")],
       say=[(0.2, "Here is that test in Step Functions: four failures, then the family alert."),
            (5.1, "In CloudWatch, Papa's photo: read by Bedrock, decided by a rule."),
            (10.3, "And in DynamoDB, his reading, with the model that read it.")]),

  dict(id="tally", beat="What is real, what is a test", kind="scene", fit=0.3,
       criterion="Idea & Impact: honest numbers, the number that changed",
       screen=f"Count-ups: 2/2 real photos read exactly · {UNIT_TESTS} tests · +{GAIN} °C warmer walk (that day's forecast) · {SYN_OK}/{SYN_N} hard test screens vs {OCR_OK} for plain OCR; each tile labelled Real or Test",
       data=lambda: dict(photos_exact=2, photos_total=2, tests=UNIT_TESTS, gain=GAIN, usual=USUAL, walk=WALK_T, walkH=WALK_H, syn_ok=SYN_OK, syn_n=SYN_N, ocr_ok=OCR_OK),
       cues=dict(t1="L0", t4="L1", t2="L1+3.5", t3="L2", honestAt="L2+1"),
       say=[(0.3, "So far: two real photos, both read exactly."),
            (0, f"On {SYN_N} hard test screens, {SYN_OK} exact and none wrong. Plain OCR: {OCR_OK}."),
            (0, f"Friday's walk would be {spoken(GAIN)} degrees warmer: a forecast, not a health result.")]),

  dict(id="trial", beat="Family trial, in his words", kind="scene", fit=0.4,
       criterion="Idea & Impact: a real elder's reaction, labelled for what it is",
       screen="Papa's real BP photo beside the grandfather's words: 'मुझे वो … बॉट बहुत पसंद आया!' (I really liked that bot!), labelled as passed on by family",
       data=lambda: dict(photo=img64(ROOT / "eval/photos/real-02.jpg")),
       say=[(0.3, "A grandfather in our family tried it too. His words: I really liked that bot!")]),

  dict(id="close", beat="Close", kind="scene", fit=1.7, fade_out=0.8,
       criterion="Demo Video: memorable close, links",
       screen="'धूप आने दीजिए। Let the sun come up first.' · live URL · @DhoopSubahBot · QR code · Team DweepLakhsa",
       data=lambda: dict(url=URL.replace("https://", ""), qr=qr64(URL)),
       say=[(0.3, "A little sunlight in an everyday morning, and a family that stays close."),
            (0, "Let the sun come up first. From team Dweep Lakhsa.")]),
]

# ---------------------------------------------------------------- helpers
def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, a))[:300]}\n{r.stderr[-2000:]}\n{r.stdout[-500:]}")
    return r

def duration(p):
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", subprocess.run([FF, "-i", str(p)], capture_output=True, text=True, errors="replace").stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])

def frame_still(src, out):
    """Fit a console crop on a 16:9 card at 2.5x, so the zoom stays sharp."""
    import cv2, numpy as np
    W, H = int(SITE_W * 2.5) // 2 * 2, int(SITE_H * 2.5) // 2 * 2
    im = cv2.imread(str(src)); k = min(W * .985 / im.shape[1], H * .97 / im.shape[0])
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    card = np.full((H, W, 3), 250, np.uint8); y, x = (H - im.shape[0]) // 2, (W - im.shape[1]) // 2
    card[y:y + im.shape[0], x:x + im.shape[1]] = im
    cv2.imwrite(str(out), card)

def polly(text):
    WORK.mkdir(parents=True, exist_ok=True)
    ssml = f'<speak><prosody rate="96%">{text}</prosody></speak>'
    f = WORK / f"say-{hashlib.sha1(ssml.encode()).hexdigest()[:10]}.mp3"
    if not f.exists():
        import boto3
        r = boto3.client("polly", region_name="ap-southeast-2").synthesize_speech(
            Engine="neural", VoiceId="Kajal", LanguageCode="en-IN", OutputFormat="mp3", SampleRate="24000", TextType="ssml", Text=ssml)
        f.write_bytes(r["AudioStream"].read())
    return f

SHOW = [("one forty-seven over one-oh-six", "147/106"), ("One eighty-six over one-oh-four", "186/104"), ("one eighty-four", "184"),
        ("one-one-two", "112"), ("over a hundred", "over 100"), ("fifteen minutes", "15 minutes"), ("twenty seconds", "20 seconds"),
        ("in six seconds", "in 6 seconds"), ("forty-seven", "47 seconds"), ("Dweep Lakhsa", "DweepLakhsa"), (f"{UNIT_TESTS} automated", f"{UNIT_TESTS} automated")]

def shown(text):
    for a, b in SHOW:
        text = text.replace(a, b)
    for x in sorted({USUAL, WALK_T, GAIN}, key=lambda v: -len(spoken(v))):
        text = text.replace(spoken(x).capitalize(), f"{x:.1f}").replace(spoken(x), f"{x:.1f}")
    text = re.sub(r"\b(\d+\.\d) degrees\b", r"\1 °C", text)
    text = text.replace(f"after {spoken(WALK_H)}", f"after {WALK_H}:00").replace("at six", "at 6:00")
    return text

def split_caption(text, limit=80):
    """Sentence-sized chunks of at most two lines, numbers as numerals."""
    text = shown(text)
    parts = [p.strip() for p in re.split(r"(?<=[.?!:])\s+", text) if p.strip()]
    out = []
    for p in parts:
        while len(p) > limit:
            cut = p.rfind(", ", 0, limit); cut = cut if cut > 20 else p.rfind(" ", 0, limit)
            out.append(p[:cut + 1].strip()); p = p[cut + 1:].strip()
        if out and (len(p) < 18 or len(out[-1]) < 18) and len(out[-1]) + len(p) <= 90:
            out[-1] += " " + p
        else:
            out.append(p)
    return out

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

# ---------------------------------------------------------------- layout (captions live in a band, never over the interface)
SITE_W, SITE_H, SITE_Y = 1652, 929, 8            # site / console picture: 86 % scale, top; caption band below
PHONE_H, PHONE_X, PHONE_Y = 1020, 90, 30

def cap_png(text, small, where):
    box = {"band": "left:50%;transform:translateX(-50%);bottom:18px;width:max-content;max-width:1640px",
           "right": "left:1100px;right:60px;bottom:22px;transform:none",
           "scene": "left:50%;transform:translateX(-50%);bottom:34px;width:max-content;max-width:1640px"}[where]
    sub = f'<small lang="en">{esc(small)}</small>' if small else ""
    return f'<div class=cap style="{box}">{text}{sub}</div>'

def main():
    # --only trial,close: re-render those segments and reuse the rest (only if nothing else in EDIT changed)
    only = set(sys.argv[2].split(",")) if sys.argv[1:2] == ["--only"] else set()
    WORK.mkdir(parents=True, exist_ok=True)
    cards, t = [], 0.0
    for s in EDIT:
        # timing: lines chain, segment length comes from the parts or from the narration
        s["audio"], s["caps"], timed, prev = [], [], [], 0.0
        for off, text in s.get("say", []):
            f = polly(text); d = duration(f)
            off = max(off, prev + 0.12); prev = off + d; timed.append((off, text, f, d))
        for off, pattern, mx, hi, en in s.get("hi", []):
            prev = max(prev, off + mx)
        if s["kind"] in ("site", "phone"):
            s["dur"] = sum(p[1] - p[0] for p in s["parts"])
        elif s["kind"] == "console":
            s["dur"] = sum(p[1] for p in s["parts"])
        else:
            s["dur"] = prev + s.get("fit", 0.4)
        if prev > s["dur"] + 0.05:
            print(f"  ! {s['id']}: narration ends {prev - s['dur']:.1f}s after the picture")
        s["t0"] = t; s["say"] = [(o, x) for o, x, _, _ in timed]
        def cue(v):
            if isinstance(v, str):
                m = re.match(r"L(\d+)(?:\+([\d.]+))?$", v)
                return round(timed[int(m[1])][0] + float(m[2] or 0), 2)
            return v
        s["cues"] = {k: cue(v) for k, v in s.get("cues", {}).items()}
        where = {"phone": "right", "site": "band", "console": "band"}.get(s["kind"], "scene")
        for off, text, f, d in timed:
            s["audio"].append((t + off, f, None))
            chunks = split_caption(text); total = sum(len(c) for c in chunks); at = off
            for c in chunks:
                span = d * len(c) / total
                s["caps"].append((at, min(at + span + (0.2 if c is chunks[-1] else 0), s["dur"]), esc(c), None)); at += span
        for off, pattern, mx, hi, en in s.get("hi", []):
            f = sorted(CLIPS.glob(pattern))[-1]
            s["audio"].append((t + off, f, mx))
            s["caps"].append((off, min(off + mx, s["dur"]), f'<span lang="hi">{esc(hi)}</span>', en))
        for i, (a, b, text, small) in enumerate(s["caps"]):
            cards.append(dict(out=str(WORK / f"cap-{s['id']}-{i}.png"), transparent=True, html=cap_png(text, small, where)))
        for i, (a, b, text) in enumerate(s.get("chips", [])):
            pos = "left:150px;top:24px" if s["kind"] != "phone" else "left:110px;top:50px"
            cards.append(dict(out=str(WORK / f"chip-{s['id']}-{i}.png"), transparent=True,
                              html=f'<div class=chip style="{pos}">{esc(text)}</div>'))
        if s["kind"] == "phone":
            for k in range(len(s["callouts"])):
                items = "".join(f'<li class="{"now" if j == k else ""}"><b>{esc(en)}</b><span lang="hi">{esc(hi)}</span></li>'
                                for j, (_, en, hi) in enumerate(s["callouts"][:k + 1]))
                cards.append(dict(out=str(WORK / f"call-{s['id']}-{k}.png"), transparent=True,
                                  html=f'<ol class=calls>{items}</ol>'))
            cards.append(dict(out=str(WORK / f"call-{s['id']}-base.png"), html=f'<div class=stage></div><p class=label>{esc(s["label"])}</p>'))
        t += s["dur"]
    total = t
    print(f"cut length {total:.1f} s ({int(total // 60)}:{total % 60:04.1f})")

    spec = WORK / "cards.json"; spec.write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
    run("node", ROOT / "tools/film/cards.js", spec)

    def render(s):
        out = WORK / f"seg-{s['id']}.mp4"
        ins, fc = [], []
        if s["kind"] == "scene":
            sp = WORK / f"scene-{s['id']}.json"
            sp.write_text(json.dumps(dict(name=s["id"], dur=round(s["dur"], 3), data=s["data"]() if "data" in s else {},
                                          cues=s.get("cues", {}), out=str(WORK / f"scene-{s['id']}.mp4"), ffmpeg=FF)), encoding="utf-8")
            run("node", ROOT / "tools/film/scene-rec.js", sp)
            ins += ["-i", WORK / f"scene-{s['id']}.mp4"]
            fc.append("[0:v]fps=30,format=rgba[base]")
        elif s["kind"] == "site":
            for j, (a, b) in enumerate(s["parts"]):
                ins += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", CLIPS / s["src"]]
                fc.append(f"[{j}:v]fps=30,scale={SITE_W}:{SITE_H}:flags=lanczos,setsar=1[p{j}]")
            n = len(s["parts"])
            fc.append(f"{''.join(f'[p{j}]' for j in range(n))}concat=n={n}:v=1:a=0[cl]")
            fc.append(f"color=c={STOCK}:s=1920x1080:r=30:d={s['dur']:.3f}[bg]")
            fc.append(f"[bg][cl]overlay={(1920 - SITE_W) // 2}:{SITE_Y}:shortest=1,format=rgba[base]")
        elif s["kind"] == "console":
            for j, (src, d, (x0, y0, x1, y1)) in enumerate(s["parts"]):
                # a sharp still, zooming slowly from the whole crop to the part being described
                still = WORK / f"still-{s['id']}-{j}.png"; frame_still(CLIPS / "stills" / src, still)
                N = int(d * 30); k = f"(1-pow(1-min(on/{int(N * .7)},1),3))"
                zw = max(x1 - x0, y1 - y0)
                ins += ["-i", still]
                fc.append(f"[{j}:v]zoompan=z='1/(1-{1 - zw:.4f}*{k})':x='iw*{x0:.4f}*{k}':y='ih*{y0:.4f}*{k}':d={N}:s={SITE_W}x{SITE_H}:fps=30,setsar=1[p{j}]")
            n = len(s["parts"])
            fc.append(f"{''.join(f'[p{j}]' for j in range(n))}concat=n={n}:v=1:a=0[cl]")
            fc.append(f"color=c={STOCK}:s=1920x1080:r=30:d={s['dur']:.3f}[bg]")
            fc.append(f"[bg][cl]overlay={(1920 - SITE_W) // 2}:{SITE_Y}:shortest=1,format=rgba[base]")
        elif s["kind"] == "phone":
            ins += ["-loop", "1", "-t", f"{s['dur']:.3f}", "-i", WORK / f"call-{s['id']}-base.png"]
            for j, (a, b, crop) in enumerate(s["parts"]):
                ins += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", CLIPS / s["src"]]
                fc.append(f"[{j + 1}:v]fps=30,crop={crop},scale=-2:{PHONE_H}:flags=lanczos,setsar=1[p{j}]")
            n = len(s["parts"])
            fc.append(f"{''.join(f'[p{j}]' for j in range(n))}concat=n={n}:v=1:a=0,pad=iw+16:ih+16:8:8:color=0x11141f[ph]")
            fc.append(f"[0:v]fps=30,format=rgba[bg];[bg][ph]overlay={PHONE_X}:{PHONE_Y}:shortest=1[base0]")
            cur = "base0"; nin = 1 + n
            starts = [a for a, _, _ in s["callouts"]] + [s["dur"]]
            for k in range(len(s["callouts"])):
                ins += ["-i", WORK / f"call-{s['id']}-{k}.png"]
                fc.append(f"[{cur}][{nin}:v]overlay=0:0:enable='between(t,{starts[k]:.2f},{starts[k + 1]:.2f})'[c{k}]")
                cur = f"c{k}"; nin += 1
            fc.append(f"[{cur}]format=rgba[base]")
        nin = sum(1 for x in ins if x == "-i")
        cur = "base"
        overlays = [(WORK / f"cap-{s['id']}-{i}.png", a, b) for i, (a, b, _, _) in enumerate(s["caps"])]
        overlays += [(WORK / f"chip-{s['id']}-{i}.png", a, b) for i, (a, b, _) in enumerate(s.get("chips", []))]
        for k, (png, a, b) in enumerate(overlays):
            ins += ["-i", png]
            fc.append(f"[{cur}][{nin + k}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[o{k}]")
            cur = f"o{k}"
        fade = f",fade=t=out:st={s['dur'] - s['fade_out']:.3f}:d={s['fade_out']}" if s.get("fade_out") else ""
        fc.append(f"[{cur}]scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,trim=duration={s['dur']:.3f},setpts=PTS-STARTPTS{fade}[v]")
        run(FF, "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(fc), "-map", "[v]",
            "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out)
        print(f"  segment {s['id']:9s} {s['dur']:5.1f} s")
        return out

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        segs = list(ex.map(lambda s: render(s) if not only or s["id"] in only else WORK / f"seg-{s['id']}.mp4", EDIT))

    lst = WORK / "segs.txt"; lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs))
    silent = WORK / "video-silent.mp4"
    run(FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent)

    ains, af, labels = [], [], []
    for s in EDIT:
        for (at, f, mx) in s["audio"]:
            i = len(labels); ains += ["-i", f]
            trim = f"atrim=0:{mx},afade=t=out:st={mx - 0.5}:d=0.5," if mx else ""
            ms = int(at * 1000)
            af.append(f"[{i + 1}:a]{trim}aresample=48000,adelay={ms}|{ms}[a{i}]")
            labels.append(f"[a{i}]")
    af.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,apad,atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5[aout]")
    run(FF, "-y", "-loglevel", "error", "-i", silent, *ains, "-filter_complex", ";".join(af),
        "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest", OUT)
    print(f"wrote {OUT.relative_to(ROOT)}  {duration(OUT):.1f} s")
    write_srt(); write_script(total)

def ts(x):
    h, r = divmod(x, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"

def write_srt():
    rows, n = [], 0
    for s in EDIT:
        for a, b, text, small in s["caps"]:
            n += 1
            plain = re.sub(r"<[^>]+>", "", text).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
            rows.append(f"{n}\n{ts(s['t0'] + a)} --> {ts(s['t0'] + b)}\n{plain}" + (f"\n{small}" if small else "") + "\n")
    (CLIPS / "dhoop-demo.srt").write_text("\n".join(rows), encoding="utf-8")
    (ROOT / "docs/demo-subtitles.srt").write_text("\n".join(rows), encoding="utf-8")

def mmss(x):
    return f"{int(x // 60)}:{int(x % 60):02d}"

def write_script(total):
    rows = []
    for s in EDIT:
        narr = " ".join(f"*({mmss(s['t0'] + o)})* {shown(x)}" for o, x in s["say"])
        for off, _, _, hi, en in s.get("hi", []):
            narr += f" *({mmss(s['t0'] + off)}, Dhoop's own Polly voice)* {hi} ({en})"
        chips = "; ".join(c for _, _, c in s.get("chips", []))
        action = {"scene": "Animated scene (tools/film/scenes.html)", "site": "Live site, headless 1080p", "phone": "Telegram Desktop, tester profile",
                  "console": "AWS console stills, slow zoom"}[s["kind"]] + (f". On screen: {chips}" if chips else "")
        rows.append(f"| {mmss(s['t0'])}–{mmss(s['t0'] + s['dur'])} | {s['screen']} | {action} | {narr} | {s['criterion']} |")
    doc = f"""# Demo script: Dhoop ({mmss(total)})

Generated by `tools/film/cut.py` from the same edit list that builds the video and `docs/demo-subtitles.srt`, so they cannot drift apart.
Rules we set ourselves: problem by 0:12, AWS by 0:30, product by 0:50, 15–25 s of consoles, captions burned in, nothing sped up, under 3:00.

**Numbers in this cut** come from the recordings themselves: Papa's real photo read as {RD['systolic']}/{RD['diastolic']} · {RD['pulse']} by `{RD.get('model_id')}`; the Open-Meteo forecast for Patna on {DATE}: {USUAL:.1f} °C at 6:00, {WALK_T:.1f} °C at {WALK_H}:00 (+{GAIN} °C); {UNIT_TESTS} unit tests.
**Voice:** Amazon Polly Kajal (en-IN, neural) narrates, an AI voice disclosed on the closing frame. The Hindi answers are Dhoop's own Polly output. A team member's own voice can replace the narration using the same lines and timings.
**Cuts:** no footage is sped up. Where waiting time is cut, a chip on screen says how much and why.

| Time | Screen | Action | Narration | Criterion it scores |
|---|---|---|---|---|
""" + "\n".join(rows) + """

## What is real in each shot

- **Hook and Telegram:** Papa's real reading on his own Omron, shown with his consent (cropped to the machine). On Telegram the photo is pasted into the bot chat on our tester profile and read live by Amazon Bedrock. The walk prompt that follows arrives in seconds because the tester profile uses demo timers, which the messages label.
- **Website:** the public site, recorded headless at 1080p. The clock is set to 6:00 AM; the forecast is the day's real one. The cursor is drawn so viewers can follow it.
- **Family loop:** a real AWS Step Functions run started from the site. Its rest is 20 s instead of 15 min, and 15 s of that wait is cut and labelled. The son's phone is a mock-up showing the real alert text.
- **It failed for real:** the 18 Dec, 06:45 IST run is a real `FAILED` execution. The two tests ran on live AWS the same day at 16:57 with a throwaway profile (`docs/safety-audit.md`).
- **Consoles:** real AWS console screens in ap-southeast-2, shown as stills with a slow zoom; account details are cropped out.
- **Family trial:** the grandfather's words reached us through his family as text; the photo beside them is Papa's machine, not his. "…" replaces one garbled word (`docs/user-research.md`).
- **Tally:** the temperature gain is a forecast for one morning, not a health outcome. The drawn screens are synthetic and labelled as such (`eval/README.md`).

## Still open

- Re-record the narration in a team member's own voice (optional; same lines and timings).
- After the pilot, add real-morning numbers to the tally (`[ADD METRIC]` until then).
- Upload unlisted to YouTube, check signed out, and put the live URL and repo in the description.
"""
    (ROOT / "docs/demo-script.md").write_text(doc, encoding="utf-8")
    print("wrote docs/demo-script.md, docs/demo-subtitles.srt")

if __name__ == "__main__":
    main()
