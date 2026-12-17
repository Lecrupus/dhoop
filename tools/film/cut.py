"""Builds the Dhoop demo video. One source of truth: the EDIT list below drives the picture,
the narration, the burned-in captions, the .srt subtitles and docs/demo-script.md.

    python tools/film/cut.py      # -> clips/dhoop-demo.mp4, clips/dhoop-demo.srt, docs/demo-script.md

Inputs (git-ignored, recorded by tools/film/*): clips/W1-site-photo.mp4, clips/W2-site-escalate.mp4,
clips/TG1-photo-to-voice.webm, clips/A9*.webm, eval/photos/real-02.jpg. Needs node + playwright,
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
UNIT_TESTS = 131                            # tests/unit, `python -m pytest -q` (18 Dec)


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
       parts=[(3.0, 12.2), (22.6, 33.4)],
       criterion="Design & Usability: answer first, numbers he can fix, an honest forecast",
       screen="Live site: photo upload → readings fill (147/106/92) → answer with postmark → morning strip (usual 6:00 vs walk after 8:00)",
       chips=[(9.2, 11.6, "Cut: 10 s (voice playing, scrolling)")],
       say=[(0.3, "The same check works on our website, with no login."),
            (0, "The numbers land in three boxes he can correct, and the answer gets its postmark."),
            (9.4, f"The morning strip shows why: {spoken(USUAL)} degrees at six, {spoken(WALK_T)} after {spoken(WALK_H)}."),
            (0, "Warmer is not a medical all-clear, so it still says: go only if you feel completely fine.")]),

  dict(id="family", beat="Family alerts: a real Step Functions run", kind="site", src="W2-site-escalate.mp4",
       parts=[(3.0, 16.6), (26.9, 46.6)],
       criterion="Built on AWS + Idea & Impact: the loop closes on a person, honestly worded",
       screen="Live site: 186/104 → red → timeline (Step Functions) → re-check 184/102 → son's phone mock-up → 'मैंने कॉल कर लिया' → run finished",
       chips=[(13.6, 16.6, "Cut: 10 s of the demo rest (demo 20 s, real 15 min)")],
       say=[(0.3, "When the numbers are dangerous, Papa isn't left alone with them."),
            (0, "One eighty-six over one-oh-four: no walk. Step Functions starts a real run, and waits."),
            (0, "In real life he rests fifteen minutes; here, twenty seconds. Then it asks him to measure again."),
            (0, "Still one eighty-four. So his son is alerted, again and again, up to four times, until someone taps: I called."),
            (0, "That tap only means someone says they called. If nobody answers, Papa is told to call someone himself, or one-one-two.")]),

  dict(id="arch", beat="How AWS fits", kind="scene", fit=0.5,
       criterion="Built on AWS: each service is a verb in the story",
       screen="Animated data flow: photo → Bedrock (Rekognition backup) → Lambda rules + Open-Meteo → Polly; branch: Step Functions, EventBridge, DynamoDB",
       cues=dict(a0="L0", a1="L0+1.2", a2="L0+2.6", a3="L1", a4="L1+1.6", a5="L1+3.4", a6="L2", a7="L2+1.8", a8="L2+3.6", motto="L3"),
       say=[(0.3, "The photo goes to Amazon Bedrock, with Rekognition as a backup."),
            (0, "Lambda checks fixed rules against the Open-Meteo forecast, and Polly speaks the answer in Hindi."),
            (0, "Step Functions runs the follow-ups, EventBridge the morning reminder, and DynamoDB keeps every reading."),
            (0, "AI reads. Rules decide. People stay in the loop.")]),

  dict(id="medical", beat="Medical feedback → changes", kind="scene", fit=0.5,
       criterion="Idea & Impact: real expert evidence and what changed because of it",
       screen="Five feedback cards: quote → risk → change (dizziness, pulse, 3-minute window, alert fatigue, OCR)",
       cues=dict(m1="L0+1.2", m2="L1", m3="L1+2.2", m4="L2", m5="L2+2.2", noteAt="L2+2.6"),
       say=[(0.3, "A fourth-year medical student reviewed our thresholds on a recorded call."),
            (0, "Dizziness alone now means: sit down and tell the family. A cold sweat means one-one-two."),
            (0, "A resting pulse over a hundred means wait. And when Papa replies, the alerts stop.")]),

  dict(id="proof", beat="It really runs: AWS consoles", kind="console",
       parts=[("A9a-stepfunctions-graph.webm", 0.0, 5.4), ("A9b-cloudwatch-decisions.webm", 2.0, 7.4), ("A9c-dynamodb-reading.webm", 6.0, 11.4)],
       criterion="Built on AWS: real consoles, account details cropped",
       screen="AWS console: Step Functions execution graph → CloudWatch decision log → DynamoDB reading item (ap-southeast-2)",
       chips=[(0, 16.2, "Real AWS console · account details cropped")],
       say=[(0.3, "And it really runs. Here is a Step Functions run, state by state, in the AWS console."),
            (5.6, "Every decision is logged in CloudWatch, with the rule that made it."),
            (11.0, "And every reading is stored in DynamoDB, with the model that read it.")]),

  dict(id="tally", beat="What is real so far", kind="scene", fit=0.6,
       criterion="Idea & Impact: honest numbers, the number that changed",
       screen=f"Count-ups: 2/2 real photos read exactly · {UNIT_TESTS} tests · +{GAIN} °C warmer walk (today's forecast) · 1 medical review",
       data=lambda: dict(photos_exact=2, photos_total=2, tests=UNIT_TESTS, gain=GAIN, usual=USUAL, walk=WALK_T, walkH=WALK_H, reviews=1),
       cues=dict(t1="L0", t2="L0+2.4", t3="L1", t4="L1+2.5", honestAt="L1+3"),
       say=[(0.3, f"So far: two real BP photos, both read exactly, and {UNIT_TESTS} automated tests."),
            (0, f"On this morning's forecast, the walk is {spoken(GAIN)} degrees warmer: a forecast, not a health result. Real family mornings start today.")]),

  dict(id="close", beat="Close", kind="scene", fit=2.2, fade_out=1.0,
       criterion="Demo Video: memorable close, links",
       screen="'धूप आने दीजिए। Let the sun come up first.' · live URL · @DhoopSubahBot · QR code · Team DweepLakhsa",
       data=lambda: dict(url=URL.replace("https://", ""), qr=qr64(URL)),
       say=[(0.3, "Dhoop brings a little sunlight into an everyday morning, and keeps the family close."),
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
        ("three minutes, not two", "3 minutes, not 2"), ("Dweep Lakhsa", "DweepLakhsa"), (f"{UNIT_TESTS} automated", f"{UNIT_TESTS} automated")]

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
    box = {"band": "left:50%;transform:translateX(-50%);bottom:18px;max-width:1500px",
           "right": "left:1100px;right:60px;bottom:44px;transform:none",
           "scene": "left:50%;transform:translateX(-50%);bottom:34px;max-width:1500px"}[where]
    sub = f'<small lang="en">{esc(small)}</small>' if small else ""
    return f'<div class=cap style="{box}">{text}{sub}</div>'

def main():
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
            s["dur"] = sum(b - a for _, a, b in s["parts"])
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

    segs = []
    for s in EDIT:
        out = WORK / f"seg-{s['id']}.mp4"; segs.append(out)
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
            for j, (src, a, b) in enumerate(s["parts"]):
                ins += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", CLIPS / src]
                fc.append(f"[{j}:v]fps=30,scale={SITE_W}:-2:flags=lanczos,pad={SITE_W}:{SITE_H}:0:(oh-ih)/2:color=0x11141f,setsar=1[p{j}]")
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
                  "console": "AWS console recordings"}[s["kind"]] + (f". On screen: {chips}" if chips else "")
        rows.append(f"| {mmss(s['t0'])}–{mmss(s['t0'] + s['dur'])} | {s['screen']} | {action} | {narr} | {s['criterion']} |")
    doc = f"""# Demo script: Dhoop ({mmss(total)})

Generated by `tools/film/cut.py` from the same edit list that builds the video and `docs/demo-subtitles.srt`, so they cannot drift apart.
Rules (CLAUDE.md §10): problem by 0:12, AWS by 0:30, product by 0:50, 15–25 s of consoles, captions burned in, nothing sped up, under 3:00.

**Numbers in this cut** come from the recordings themselves: Papa's real photo read as {RD['systolic']}/{RD['diastolic']} · {RD['pulse']} by `{RD.get('model_id')}`; the Open-Meteo forecast for Patna on {DATE}: {USUAL:.1f} °C at 6:00, {WALK_T:.1f} °C at {WALK_H}:00 (+{GAIN} °C); {UNIT_TESTS} unit tests.
**Voice:** Amazon Polly Kajal (en-IN, neural) narrates, an AI voice disclosed on the closing frame. The Hindi answers are Dhoop's own Polly output. A team member's own voice can replace the narration using the same lines and timings.
**Cuts:** no footage is sped up. Where waiting time is cut, a chip on screen says how much and why.

| Time | Screen | Action | Narration | Criterion it scores |
|---|---|---|---|---|
""" + "\n".join(rows) + """

## What is real in each shot

- **Hook and Telegram:** Papa's real reading on his own Omron, shown with his consent (cropped to the machine). On Telegram the photo is pasted into the bot chat on our tester profile and read live by Amazon Bedrock. The walk prompt that follows arrives in seconds because the tester profile uses demo timers, which the messages label.
- **Website:** the public site, recorded headless at 1080p. The clock is set to 6:00 AM; the forecast is the day's real one. The cursor is drawn so viewers can follow it.
- **Family loop:** a real AWS Step Functions run started from the site. Its rest is 20 s instead of 15 min, and 10 s of that wait is cut and labelled. The son's phone is a mock-up showing the real alert text.
- **Consoles:** real recordings of the AWS console in ap-southeast-2, with the account ID cropped out.
- **Tally:** the temperature gain is a forecast for one morning, not a health outcome. Real family mornings start 18 Dec.

## Still open

- Re-record the narration in a team member's own voice (optional; same lines and timings).
- After the pilot, add real-morning numbers to the tally (`[ADD METRIC]` until then).
- Upload unlisted to YouTube, check signed out, and put the live URL and repo in the description.
"""
    (ROOT / "docs/demo-script.md").write_text(doc, encoding="utf-8")
    print("wrote docs/demo-script.md, docs/demo-subtitles.srt")

if __name__ == "__main__":
    main()
