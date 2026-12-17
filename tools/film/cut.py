"""Builds the demo video from the recorded clips. One source of truth: the EDIT list below
drives the video, the burned-in captions and docs/demo-script.md.

    python tools/film/cut.py            # -> clips/dhoop-demo-draft.mp4 + docs/demo-script.md

Needs: clips/*.webm|mp4 (git-ignored), node + playwright (for cards), a full ffmpeg
(imageio-ffmpeg), AWS credentials for Polly (ap-southeast-2).

Narration in this draft is Amazon Polly (Kajal, en-IN, neural): an AI voice, disclosed
on the closing card and in the README. The final cut should be re-voiced by the team.
"""
import base64, hashlib, json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ROOT / "clips"
WORK = CLIPS / ".cut"
FF = (CLIPS / ".ffpath").read_text().strip() if (CLIPS / ".ffpath").exists() else "ffmpeg"
OUT = CLIPS / "dhoop-demo-draft.mp4"
URL = "pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com"

def img64(p):
    return "data:image/jpeg;base64," + base64.b64encode(Path(p).read_bytes()).decode()

# ---------------------------------------------------------------- the edit
# kind: card | site | phone | console
# say: [(offset_s, text)]  narration (English, Polly)   hi: [(offset_s, file, max_s, hindi, english)]
EDIT = [
  dict(id="intro", beat="0:00 Team intro", kind="card", fit=0.2, fade_in=0.6, criterion="Demo Video (who made it)",
       screen="Team DweepLakhsa presents: Dhoop",
       html=lambda: """<div class=bg style="background:radial-gradient(circle at 50% 118%,#f6b24e 0,#f3c98a 22%,#f4e3c6 48%,#f7efe2 75%)"></div>
<div style="position:absolute;left:0;right:0;top:300px;text-align:center">
<div class=kick style="font-size:34px;letter-spacing:.18em">Team DweepLakhsa presents</div>
<div style="font-size:150px;font-weight:800;line-height:1.05;margin-top:26px"><span class=hi style="color:#e8922e">धूप</span> Dhoop</div>
<div class=mid style="margin-top:26px">Winter Hacks 2026 · WeMakeDevs × AWS Builder Center</div></div>""",
       say=[(0.15, "Team Dweep Lakhsa presents: Dhoop.")]),
  dict(id="open", beat="0:03 Person + painful moment", kind="card", fit=0.2, criterion="Idea & Impact (persona, winter moment, cited pain)",
       screen="Papa's real BP photo + Patna 6 AM forecast",
       html=lambda: f"""<div class=bg></div>
<img src="{img64(ROOT/'eval/photos/real-02.jpg')}" style="position:absolute;left:110px;top:110px;height:760px;border-radius:26px;box-shadow:0 10px 40px rgba(0,0,0,.25)">
<div class=side><div class=kick>Patna · December · 6:00 AM</div>
<div class=big><span class=sun>10.4 °C</span> outside.<br>BP 147/106.</div>
<div class=mid>Papa's real reading, on his own machine.<br>Should he step out for his walk now?</div>
<div class=src>In North India, systolic BP ran 9 mmHg higher in winter than summer (Goyal et al., Indian Heart J 2018).<br>6 AM temperature: today's Open-Meteo forecast for Patna, 17 Dec.</div></div>""",
       say=[(0.15, "Patna, December. Six A M, ten degrees, time for the morning walk. Papa's real reading: one forty-seven over one-oh-six. Should he step out now?")]),

  dict(id="promise", beat="0:12 Promise + AWS by role", kind="card", fit=0.2, criterion="Built on AWS (services named by role by 0:30)",
       screen="Dhoop: one photo → four AWS services, each a verb",
       html=lambda: """<div class=bg></div>
<div style="position:absolute;left:120px;top:110px;right:120px">
<div class=kick>Dhoop · धूप · @DhoopSubahBot on Telegram</div>
<div class=big>One photo of the BP machine.<br>One answer, out loud, in Hindi.</div>
<table>
<tr><td class=s>Amazon Bedrock</td><td>reads the BP screen (Nova Lite · Rekognition fallback)</td></tr>
<tr><td class=s>AWS Lambda</td><td>decides with fixed rules + the hourly forecast: walk · wait for the sun · rest · 112</td></tr>
<tr><td class=s>Amazon Polly</td><td>says it in Hindi (Kajal)</td></tr>
<tr><td class=s>AWS Step Functions</td><td>keeps alerting the family until someone confirms</td></tr>
<tr><td class=s>EventBridge · DynamoDB</td><td>wakes him before the walk · remembers every reading</td></tr>
</table></div>""",
       say=[(0.15, "He sends one photo. Amazon Bedrock reads the screen. Lambda's fixed rules check it against the hourly forecast. Amazon Polly tells him in Hindi: walk now, wait for the sun, or rest. If it's dangerous, Step Functions keeps alerting his family until someone calls.")]),

  dict(id="photo", beat="0:30 Product on real data", kind="site", src="W1-site-photo.mp4", tin=4.4, tout=30.4, criterion="Execution + Built on AWS (real photo → Bedrock, live URL)",
       screen="Live site, 1080p: Papa's photo uploaded → Bedrock reads 147/106/92 → strip moves walk 6→8 AM → 'How AWS powers this'",
       say=[(0.15, "Here's that exact photo, on our live site. Amazon Bedrock reads it: one forty-seven, one-oh-six, pulse ninety-two."),
            (8.5, "Today's real forecast says: wait for the sun."),
            (22.2, "Every step is on screen: the model, the rule, the voice.")],
       hi=[(11.7, "W1-site-photo/audio-*.mp3", 10.5,
            "आपका BP ऊपर का 147, नीचे का 106 है। यह ज़्यादा है। धूप आने दीजिए। सुबह आठ बजे के बाद वॉक पर जाइए…",
            "Your BP is 147 over 106. That's high. Let the sun come up. Walk after 8 AM…")]),

  dict(id="tg-photo", beat="0:55 Same thing on his phone", kind="phone", src="A3-reading-and-walk-back.webm", tin=13.0, tout=20.4, criterion="Design & Usability (where elders already are: Telegram, voice)",
       screen="Telegram: photo in → card + Hindi voice note out", label=("Papa's phone · Telegram", "Photo in.<br>Hindi voice note out."),
       say=[(0.15, "On his phone it's just Telegram: a photo in, a Hindi voice note back. Nothing to install, nothing to read.")]),

  dict(id="tg-sos", beat="1:07 Unwell → one button", kind="phone", src="A5-sos-one-tap.webm", tin=15.4, tout=27.6, criterion="Idea & Impact (safety loop closes on a human)",
       screen="Telegram: 🆘 'तबीयत ठीक नहीं' → family alert → '✅ मैंने कॉल कर लिया'", label=("Feeling unwell", "One big button.<br>Family alerted until someone calls."),
       say=[(0.15, "Feeling unwell? One big button, no typing."), (0.0, "His family is alerted at once, and the alert repeats, again and again, until someone taps: I called."), (0.0, "That tap closes the loop.")]),

  dict(id="expert", beat="1:22 Expert review → rule changes", kind="card", fit=0.2, criterion="Idea & Impact (real expert evidence; what we changed because of it)",
       screen="Medical review card: recorded call quotes → the rule each one changed",
       html=lambda: """<div class=bg></div>
<div style="position:absolute;left:110px;right:110px;top:80px">
<div class=kick>Every threshold reviewed on a recorded call · 4th-year MBBS student, 17 Dec</div>
<div class=big style="font-size:58px">What the expert said → what we changed</div>
<table style="font-size:31px;margin-top:28px">
<tr><td style="width:47%">“keep dizziness alone as sit down and alert family unless paired with other red flags”</td><td class=s style="white-space:normal">Dizziness alone: sit down, no walk, family told. Chest pain, breathlessness, cold sweat, vomiting: call 112</td></tr>
<tr><td>Resting pulse “over 100 is already worth a yellow warning”</td><td class=s style="white-space:normal">Pulse 101–120 → wait, don't walk yet</td></tr>
<tr><td>2 minutes is “slightly tight for an elder… 3 minutes gives them time”</td><td class=s style="white-space:normal">Symptom check waits 3 min before telling family</td></tr>
<tr><td>“as long as it avoids alert fatigue”</td><td class=s style="white-space:normal">If he replies, the silence alerts stop</td></tr>
<tr><td>Biggest risk: “OCR misreading [the] BP number”</td><td class=s style="white-space:normal">Fallback reader must find all 3 numbers, or he is asked to type them</td></tr>
</table>
<div class=src style="font-size:25px">Quotes word for word from the call; [brackets] = our transcription fixes. Named by role, agreed to be quoted. 14 new tests (126 total). Not built yet: a 12–14 °C limit for frailer 75+ (we don't store age).</div>
</div>""",
       say=[(0.15, "We had a medical student review every threshold on a recorded call, and changed the rules. Dizziness alone now means sit down, no walk, family told. Chest pain or a cold sweat means one one two. A pulse over a hundred means wait. And if he replies, the alerts stop: no alert fatigue.")]),

  dict(id="proof", beat="1:33 PROOF MOMENT, one take", kind="site", src="W2-site-escalate.mp4", tin=2.0, tout=42.2, criterion="Demo Video (proof in one take) + Built on AWS (real Step Functions run)",
       screen="Live site, one unbroken take: 186/104 → red → real Step Functions run → re-check 184/102 → son's alert → 'I called' → run finished",
       badge="One take · real AWS run · demo wait 20 s (real: 15 min)",
       say=[(0.15, "Now one take, live on AWS. One eighty-six over one-oh-four."),
            (4.9, "Lambda's rule says: no walk. Rest fifteen minutes, then check again."),
            (10.2, "Step Functions starts a real run, and waits: twenty seconds here, fifteen minutes in real life."),
            (16.6, "The run is paused on a task token. Nothing moves until he sends a new reading, or the timer runs out."),
            (23.6, "Now it asks him to check again, and he sends a new reading."),
            (27.1, "Still one eighty-four. So it alerts his son, and keeps alerting until the son taps: I called."),
            (0.0, "No tap? It alerts again, up to four times."),
            (0.0, "Done. Closed by a human.")]),

  dict(id="aws", beat="2:14 AWS consoles", kind="console", parts=[("A9a-stepfunctions-graph.webm", 0.0, 4.2), ("A9b-cloudwatch-decisions.webm", 2.0, 6.6), ("A9c-dynamodb-reading.webm", 6.0, 12.2)],
       criterion="Built on AWS (consoles: Step Functions graph, CloudWatch decision log, DynamoDB item)",
       screen="AWS console: Step Functions graph → CloudWatch decision log → DynamoDB reading item (ap-southeast-2; account ID cropped)",
       say=[(0.15, "Behind it: the real Step Functions run, state by state, in the AWS console."),
            (4.3, "Every decision, with its rule, logged in CloudWatch."),
            (8.9, "Every reading, in DynamoDB. Code, not AI, makes the safety call.")]),

  dict(id="tally", beat="2:36 Before/after tally", kind="card", fit=0.2, criterion="Idea & Impact (the number that changed) + honesty",
       screen="Tally: 6 AM walk at 10.4 °C → 8 AM at 13.9 °C (+3.5 °C); limits; URL",
       html=lambda: f"""<div class=bg></div><div class=tally>
<div class=kick>Papa · Patna · today's forecast</div>
<div class=row><div class="box before"><div class=n>10.4 °C</div><div class=l>Without Dhoop: walk at 6:00 AM</div></div>
<div class=box><div class=n>13.9 °C</div><div class=l>With Dhoop: walk after 8:00 AM, BP 147/106</div></div></div>
<div class=gain>+3.5 °C warmer walk</div>
<div class=facts>Bedrock read 2 of 2 real BP photos exactly · 126 tests · rules reviewed by a medical student<br>
Not a doctor: it never talks about medicine. Real mornings with our families: Fri 18 – Sun 20 Dec.<br>
Narration: Amazon Polly AI voice (draft).</div>
<div class=url>Try it, no login: {URL}</div></div>""",
       say=[(0.15, "Without Dhoop, a six A M walk at ten point four degrees. With Dhoop, after eight, at thirteen point nine. Three and a half degrees warmer. Try it yourself, no login.")]),
  dict(id="outro", beat="2:50 Team outro", kind="card", fit=1.0, fade_out=0.9, criterion="Demo Video (links, who made it)",
       screen="Dhoop · Team DweepLakhsa · live URL + Telegram bot",
       html=lambda: f"""<div class=bg style="background:radial-gradient(circle at 50% -10%,#f6b24e 0,#f3c98a 20%,#f4e3c6 46%,#f7efe2 75%)"></div>
<div style="position:absolute;left:0;right:0;top:250px;text-align:center">
<div style="font-size:120px;font-weight:800;line-height:1.05"><span class=hi style="color:#e8922e">धूप आने दीजिए</span></div>
<div class=mid style="font-size:46px;margin-top:18px">Let the sun come up first.</div>
<div class=url style="font-size:36px;margin-top:56px">Try it, no login: {URL}</div>
<div class=url style="font-size:36px;margin-top:10px">Telegram: @DhoopSubahBot</div>
<div class=kick style="margin-top:56px;letter-spacing:.14em">Team DweepLakhsa · Winter Hacks 2026</div>
<div class=src style="text-align:center">Built on AWS · narration: Amazon Polly AI voice (draft)</div></div>""",
       say=[(0.15, "Dhoop. Let the sun come up first. From team Dweep Lakhsa.")]),
]

# ---------------------------------------------------------------- helpers
def run(*a, quiet=True):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, a))[:300]}\n{r.stderr[-1500:]}")
    return r

def duration(p):
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", subprocess.run([FF, "-i", str(p)], capture_output=True, text=True, errors="replace").stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])

def polly(text):
    WORK.mkdir(parents=True, exist_ok=True)
    f = WORK / f"say-{hashlib.sha1(text.encode()).hexdigest()[:10]}.mp3"
    if not f.exists():
        import boto3
        r = boto3.client("polly", region_name="ap-southeast-2").synthesize_speech(
            Engine="neural", VoiceId="Kajal", LanguageCode="en-IN", OutputFormat="mp3", SampleRate="24000",
            TextType="ssml", Text=f"<speak>{text}</speak>")
        f.write_bytes(r["AudioStream"].read())
    return f

SHOW = [("one forty-seven over one-oh-six", "147/106"), ("one forty-seven, one-oh-six, pulse ninety-two", "147, 106, pulse 92"),
        ("One eighty-six over one-oh-four", "186/104"), ("one eighty-four", "184"), ("one one two", "112"),
        ("Six A M, ten degrees", "6 AM, 10 °C"), ("Without Dhoop, a six A M walk at ten point four degrees", "Without Dhoop: a 6 AM walk at 10.4 °C"), ("With Dhoop, after eight, at thirteen point nine", "With Dhoop: after 8 AM, at 13.9 °C"),
        ("after eight, at thirteen point nine", "after 8 AM, at 13.9 °C"), ("Three and a half degrees", "3.5 °C"),
        ("twenty seconds", "20 seconds"), ("fifteen minutes", "15 minutes"), ("over a hundred", "over 100"), ("B P", "BP"), ("A M", "AM"), ("Dweep Lakhsa", "DweepLakhsa")]

def split_caption(text, limit=78):
    """Sentence-sized caption chunks (at most ~2 lines each), numbers as numerals."""
    for a, b in SHOW:
        text = text.replace(a, b)
    parts = [p.strip() for p in re.split(r"(?<=[.?!:])\s+", text) if p.strip()]
    out = []
    for p in parts:
        while len(p) > limit:
            cut = p.rfind(", ", 0, limit)
            cut = cut if cut > 20 else p.rfind(" ", 0, limit)
            out.append(p[:cut + 1].strip()); p = p[cut + 1:].strip()
        if out and (len(p) < 18 or len(out[-1]) < 18) and len(out[-1]) + len(p) <= 90:
            out[-1] += " " + p
        else:
            out.append(p)
    return out

def caption_html(text, small=None, badge=None):
    h = f'<div class=cap>{text}{f"<small>{small}</small>" if small else ""}</div>' if text else ""
    return h + (f'<div class=badge>{badge}</div>' if badge else "")

# ---------------------------------------------------------------- build
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    cards, plan, t = [], [], 0.0
    for s in EDIT:
        if s.get("fit") is not None:
            s["dur"] = max(off + duration(polly(text)) for off, text in s["say"]) + s["fit"]
        if s["kind"] in ("site", "phone"):
            s["dur"] = s["tout"] - s["tin"]
        elif s["kind"] == "console":
            s["dur"] = sum(b - a for _, a, b in s["parts"])
        s["t0"] = t
        if "html" in s:
            cards.append(dict(out=str(WORK / f"card-{s['id']}.png"), html=s["html"]()))
        if s["kind"] == "phone":
            k, line = s["label"]
            cards.append(dict(out=str(WORK / f"card-{s['id']}.png"), html=f'<div class=bg></div><div class=side style="left:820px;top:230px"><div class=kick>{k}</div><div class=big style="font-size:64px">{line}</div><div class=src>🎬 Recorded on our tester profile with demo timers (seconds instead of minutes).</div></div>'))
        # narration + captions
        s["audio"], s["caps"] = [], []
        prev_end, timed = 0.0, []
        for off, text in s.get("say", []):
            f = polly(text); d = duration(f)
            off = max(off, prev_end + 0.15); prev_end = off + d; timed.append((off, text))
            if off + d > s["dur"] + 0.05:
                print(f"  ! {s['id']}: line at {off}s runs {off + d - s['dur']:.1f}s past the segment")
            s["audio"].append((t + off, f, None))
            chunks = split_caption(text); total_chars = sum(len(c) for c in chunks); at = off
            for c in chunks:
                span = d * len(c) / total_chars
                s["caps"].append((at, min(at + span + (0.25 if c is chunks[-1] else 0.0), s["dur"]), c, None)); at += span
        if timed:
            s["say"] = timed
        for off, pattern, max_s, hi, en in s.get("hi", []):
            f = sorted(CLIPS.glob(pattern))[-1]; d = min(duration(f), max_s)
            s["audio"].append((t + off, f, max_s))
            s["caps"].append((off, off + d + 0.3, f'<span class=hi>{hi}</span>', en))
        spans = sorted((a, b) for a, b, _, _ in s["caps"])
        for (a1, b1), (a2, b2) in zip(spans, spans[1:]):
            if a2 < b1 - 0.3 and b1 - a2 > 0.3:
                print(f"  ! {s['id']}: lines overlap at {a2:.1f}s (previous ends {b1:.1f}s)")
        for i, (a, b, text, small) in enumerate(s["caps"]):
            cards.append(dict(out=str(WORK / f"cap-{s['id']}-{i}.png"), transparent=True,
                              html=caption_html(text, small)))
        if s.get("badge"):
            cards.append(dict(out=str(WORK / f"badge-{s['id']}.png"), transparent=True, html=caption_html("", badge=s["badge"])))
        t += s["dur"]
    total = t
    print(f"cut length {total:.1f} s ({int(total // 60)}:{total % 60:04.1f})")

    spec = WORK / "cards.json"; spec.write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
    run("node", ROOT / "tools/film/cards.js", spec)

    # segments
    segs = []
    for s in EDIT:
        out = WORK / f"seg-{s['id']}.mp4"; segs.append(out)
        ins, fc = [], []
        if s["kind"] == "card":
            ins += ["-loop", "1", "-t", f"{s['dur']:.3f}", "-i", WORK / f"card-{s['id']}.png"]
            fc.append("[0:v]fps=30,format=rgba[base]")
        elif s["kind"] == "site":
            ins += ["-ss", f"{s['tin']:.3f}", "-t", f"{s['dur']:.3f}", "-i", CLIPS / s["src"]]
            fc.append("[0:v]fps=30,scale=1920:1080,format=rgba[base]")
        elif s["kind"] == "phone":
            ins += ["-loop", "1", "-t", f"{s['dur']:.3f}", "-i", WORK / f"card-{s['id']}.png",
                    "-ss", f"{s['tin']:.3f}", "-t", f"{s['dur']:.3f}", "-i", CLIPS / s["src"]]
            fc.append("[1:v]fps=30,scale=-2:1000:flags=lanczos,pad=iw+12:ih+12:6:6:color=0x11141f[ph]")
            fc.append("[0:v]fps=30,format=rgba[bg];[bg][ph]overlay=200:34:shortest=1[base]")
        elif s["kind"] == "console":
            parts = []
            for j, (src, a, b) in enumerate(s["parts"]):
                ins += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", CLIPS / src]
                fc.append(f"[{j}:v]fps=30,scale=1920:-2:flags=lanczos,pad=1920:1080:0:0:color=0x11141f,setsar=1[p{j}]")
                parts.append(f"[p{j}]")
            fc.append(f"{''.join(parts)}concat=n={len(parts)}:v=1:a=0,format=rgba[base]")
        n_in = sum(1 for x in ins if x == "-i")
        cur = "base"
        overlays = [(WORK / f"cap-{s['id']}-{i}.png", a, b) for i, (a, b, _, _) in enumerate(s["caps"])]
        if s.get("badge"):
            overlays.append((WORK / f"badge-{s['id']}.png", 0, s["dur"]))
        for k, (png, a, b) in enumerate(overlays):
            ins += ["-i", png]
            fc.append(f"[{cur}][{n_in + k}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[o{k}]")
            cur = f"o{k}"
        fades = (f",fade=t=in:st=0:d={s['fade_in']}" if s.get("fade_in") else "") + (f",fade=t=out:st={s['dur'] - s['fade_out']:.3f}:d={s['fade_out']}" if s.get("fade_out") else "")
        fc.append(f"[{cur}]format=yuv420p,trim=duration={s['dur']:.3f},setpts=PTS-STARTPTS{fades}[v]")
        run(FF, "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(fc), "-map", "[v]",
            "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", out)
        print(f"  segment {s['id']:9s} {s['dur']:5.1f} s")

    lst = WORK / "segs.txt"; lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs))
    silent = WORK / "video-silent.mp4"
    run(FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent)

    # audio: every line placed at its absolute time
    ains, af, labels = [], [], []
    for s in EDIT:
        for (at, f, max_s) in s["audio"]:
            i = len(labels); ains += ["-i", f]
            trim = f"atrim=0:{max_s},afade=t=out:st={max_s - 0.6}:d=0.6," if max_s else ""
            ms = int(at * 1000)
            af.append(f"[{i + 1}:a]{trim}aresample=48000,adelay={ms}|{ms}[a{i}]")
            labels.append(f"[a{i}]")
    af.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,apad,atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5[aout]")
    run(FF, "-y", "-loglevel", "error", "-i", silent, *ains, "-filter_complex", ";".join(af),
        "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-shortest", OUT)
    print(f"wrote {OUT.relative_to(ROOT)}  {duration(OUT):.1f} s")
    write_script(total)

def mmss(x):
    return f"{int(x // 60)}:{int(x % 60):02d}"

def write_script(total):
    rows = []
    for s in EDIT:
        narr = " ".join(f"*({mmss(s['t0'] + o)})* {txt.replace('A M', 'AM').replace('B P', 'BP')}" for o, txt in s.get("say", []))
        for off, _, _, hi, en in s.get("hi", []):
            narr += f" *({mmss(s['t0'] + off)}, Polly Hindi from the app)* {hi} ({en})"
        action = s.get("badge", "") or {"card": "Title card", "site": "Live site, headless 1080p", "phone": "Telegram clip (tester profile, demo timers)", "console": "AWS console clips"}[s["kind"]]
        rows.append(f"| {mmss(s['t0'])}–{mmss(s['t0'] + s['dur'])} | {s['screen']} | {action} | {narr} | {s['criterion']} |")
    doc = f"""# Demo script: Dhoop ({mmss(total)}, draft 1)

Generated by `tools/film/cut.py` from the same edit list that builds the video, so the two cannot drift.
Rules (CLAUDE.md §10): problem by 0:12, AWS by 0:30, product by 0:50, proof in one take, 15–25 s of consoles, captions burned in, nothing sped up, under 3:00.

**Voice:** this draft uses Amazon Polly (Kajal, en-IN neural): an AI voice, disclosed on the closing card and in the README. The final cut should be re-recorded in a team member's own voice over the same timings.

| Time | Screen | Action | Narration | Criterion it scores |
|---|---|---|---|---|
""" + "\n".join(rows) + """

## What's real in each shot

- **Papa's photo (0:00, 0:30):** a real reading on his own machine, 147/106/92, cropped to the screen; he agreed to appear. Read live by Amazon Bedrock (`amazon.nova-lite-v1:0`) on the public site during recording.
- **Forecast numbers (0:00, tally):** today's Open-Meteo hourly forecast for Patna (17 Dec): 10.4 °C at 6 AM, 13.9 °C at 8 AM. The 6 AM time is simulated by the demo clock; the reading was taken in the evening.
- **Proof moment:** a real AWS Step Functions execution started by the public site, filmed in one unbroken take. The rest wait is 20 s instead of 15 min (labelled on screen and on the site).
- **Telegram clips:** recorded on our tester profile with demo timers (labelled on screen). No personal chats are visible.
- **Consoles:** real AWS console recordings in ap-southeast-2 with the account ID cropped out.

## Still to do before the final cut

- [ ] Re-voice in a team member's own voice (same lines, same timings).
- [ ] Replace or add to the tally with **real mornings** (Fri 18 – Sun 20 Dec): `[ADD METRIC]` warmer-walk average, number of mornings.
- [ ] Optional: re-film the DynamoDB / CloudWatch console shots on a Bedrock photo reading (the current ones show a typed reading).
- [ ] Optional: a short clip of Papa or Dadaji using it, with consent on camera.
- [ ] Upload unlisted to YouTube, check signed out, put the live URL and repo in the description.
"""
    (ROOT / "docs/demo-script.md").write_text(doc, encoding="utf-8")
    print("wrote docs/demo-script.md")

if __name__ == "__main__":
    main()
