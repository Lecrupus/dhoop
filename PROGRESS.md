# PROGRESS: Dhoop build log (IST)

Newest entries at the top. Every decision, what shipped, what's next, blockers.

## Thu 17 Dec 2026

**19:40**: **Irregular-heartbeat icon + a safety fix found on a real photo.**
- Bedrock now also reports the machine's irregular-heartbeat icon (`true` / `false` / `null`, optional, never fails a reading). Seen → treated like the reported symptom: R1B_STOP_WALK, sit down, no walk, family told with the reason. On real-01 (Omron) Nova Lite and Nova Pro said false/null in 4 runs, so no false alarm there. **Not yet tested on a screen that really shows the icon**: no such photo.
- Second real photo (real-02): the user's photo of a family member taking a reading; **cropped to the machine before any AI saw it** (the face was in frame). Screen 147/106/92. Bedrock: 147/106/92 exact, 0.95. **Rekognition (fallback): 106/92, judged OK at 0.885**: it missed "147", so a 147/106 reading would have been acted on as 106/92. Fixed: the Rekognition path now needs all three numbers or it asks him to type them. On both real photos it now asks to type; it no longer acts on a wrong reading. Regression test added from this exact case.
- Eval labels: 2 real photos so far (both read exactly by Bedrock). n = 2: not an accuracy figure.
- 126 tests. Deployed; live /api/try on real-01 → Bedrock 141/103/100, icon null, 🟡 R4.

**19:15**: **First real photo, read correctly by Bedrock.** A phone photo of an Omron upper-arm machine on a blanket, indoor evening light, sent through the Telegram bot. Screen: 141/103, pulse 100. Bedrock (`amazon.nova-lite-v1:0`): 141/103/100, all three exact, confidence 0.95, 815 ms. Decision 🟡 R4 (diastolic ≥ 100), and after 16:00 with no warm hour left → "no outdoor walk today". Saved as `eval/photos/real-01.jpg` (git-ignored) + a row in `eval/labels.csv` (true numbers read from the photo). n = 1: not an accuracy figure yet; 9 more to go.
- Seen on the screen but not read by Dhoop: Omron's status icons next to the numbers. The medical reviewer said the irregular-heartbeat icon should stop the walk; the reader doesn't look for it yet.

**18:56**: First photo through the Telegram bot with Bedrock as reader: read 120/80 pulse 91, all correct, `amazon.nova-lite-v1:0`, confidence 0.95, 724 ms. **But the image was a manufacturer's product photo** (clean cut-out on white), not a phone photo of a real machine, so it doesn't count as real-world evidence and isn't used in the eval or video. Still needed: phone photos of Papa's machine.

**18:47**: **Bedrock works.** Converse on amazon.nova-lite-v1:0 in ap-southeast-2 answered "OK" (blocked from 08:02 to 17:32). Live smoke test on /api/try with a synthetic BP-screen image (drawn for the test, not a real machine, not committed): read 152/94 pulse 78, `path: bedrock`, `amazon.nova-lite-v1:0`, confidence 0.95, 601 ms, decision 🟢 R6. No code change needed: Bedrock was always the primary reader; Rekognition stays the labelled fallback. Hourly check stopped. Next: real photos of Papa's machine for eval/labels.csv, and re-film A9b/A9c so the console shows a Bedrock reading.

**17:32**: Hourly Bedrock check: still "Operation not allowed". Plan B decision due 18:00.

**16:32**: Hourly Bedrock check: still "Operation not allowed".

**15:32**: Hourly Bedrock check: still "Operation not allowed".

**14:32**: Hourly Bedrock check: still "Operation not allowed".

**14:30**: **No crying wolf** (the reviewer's alert-fatigue condition). Family alerts now record why they started. If family is being reminded only because he went quiet (walk not reported, morning check-in missed), any message, photo or button from him ends the reminders (Step Functions task succeeds with `replied`) and family gets "उन्होंने जवाब दे दिया". Red BP, 🆘, reported symptoms and stop-walk symptoms keep repeating until a family member taps. 117 tests (7 new). Deployed.
- **Live check, 14:10–14:12 (test profile, demo timers, labelled):** forced missed check-in → "क्या आप ठीक हैं?" unanswered → 🟠 family alert 14:11:20 → second reminder 14:12:20 (no reply yet, 60 s demo timer) → user typed a message → run ended 14:12:45 with `{"acked": false, "replied": true}`, log `silence_alert_ended why=missed_checkin`; no third reminder.

**14:05**: **Thresholds reviewed by a medical student** (4th-year MBBS, Mumbai; role only, consent on the recording). The user called; I transcribed the call with Amazon Transcribe in our account (en-IN, 4 min 42 s), then deleted the audio and the job. Answers and quotes: `docs/user-research.md`.
- Agreed as is: 180/110 + 15 min rest; +25 above own normal; systolic < 90; pulse 50/120; 10/12 °C; walk +20 min and missed check-in timers.
- Changed: cold sweat and sudden nausea → 112. **Dizziness alone is no longer 112:** new `R1B_STOP_WALK` (dizziness, fever, irregular-beat icon) = sit down, no walk, family told; 112 only with a red-flag symptom. Resting pulse 101–120 → yellow. Yellow cards: "only if you feel completely fine, otherwise skip today". Green cards: "feel unwell? don't go, press 🆘" (the reviewer's "false reassurance" risk). Symptom confirm wait 2 → 3 min.
- Not changed, and why: 12–14 °C for frailer 75+ (we don't store age); "backup contact after 30 min" (every linked relative is already alerted at once). The reviewer's alert-fatigue warning points at a known gap: a silence alert keeps repeating to family even after he replies. Next to fix.
- 110 tests (was 96). Deployed; live /api/try checked: pulse 108 → 🟡 R4, dizziness → 🔴 R1B_STOP_WALK.

**13:32**: Hourly Bedrock check: still "Operation not allowed". AWS verification email replied "use Support"; Support not answered yet. Next: ask on the event Discord, file a written Support case; decide Plan B (teammate account for Bedrock only, or Rekognition as the reader, stated plainly) at 18:00.

**12:32**: Hourly Bedrock check: still "Operation not allowed". Verification email drafted for the user; user is on AWS Support live chat.

**12:10**: A9 recorded: AWS consoles in the user's Chrome, as three clips (`A9a` Step Functions graph of the A4 high-BP run: Route → RestBeforeRecheck → AskForRecheck → StillOutOfRange → AlertFamily ×2 → FamilyResponded; `A9b` the CloudWatch dashboard with every decision; `A9c` the DynamoDB reading item 184/102, red, rule R2_SEVERE_HIGH). The recorder now takes `-Process` and `-CropTop`, so the browser's address bar (it holds the account ID) and the account menu stay out of frame. A first take showed the address bar; it was deleted unwatched.
- Honest gap on screen: every reading so far says `model_id: typed-by-user`, because Bedrock is still blocked and no photo has been sent yet. Once a real photo is read (Bedrock, or Rekognition until then), re-film A9b/A9c so the console shows the AI reader at work.

**12:00**: All 8 feature clips recorded (A1–A8, `clips/`, not in git). Family alerts for filming now go to the user's own account (teammate unlinked from the test profile; the last running test alert was stopped).
- **Bug found while filming, fixed:** the daily missed-check-in guard (NudgeFn) had no `STATE_MACHINE_ARN` and no `states:StartExecution`, so in production it would have silently done nothing every morning. Fixed in the template; added `tests/unit/test_template.py` so every function that starts follow-ups is checked; `_start_followup` now logs `followup_not_started` instead of failing silently.
- New: typed Hinglish symptoms ("mujhe chakkar aa rhe hai") get the same confirm-or-family flow as voice notes.
- Small fixes: demo label on the symptom question; literal asterisks in the family welcome. Recorder now picks Telegram's main window, not a notification popup. 96 tests.
- A8 is typed, not spoken (at the user's request). A7 is 4 min long because it ran during the fix: trim it to the last ~25 s.

**11:39**: Hourly Bedrock check: still "Operation not allowed".

**11:40**: Filming feature clips from Telegram Desktop (window recorder `tools/film/rec.ps1`, clips kept out of git). Recorded: A1 onboarding, A2 morning reminder (triggered by hand at 11:28; normally 05:45), A3 reading → walk → "लौट आया", A6 walk silence → "क्या आप ठीक हैं?" → family alerted (demo timers, labelled). Fixed two wording bugs seen on camera: a 🟡 card said "wait for the sun" and "walk now" together when it was already warm; "did you wait for the sun?" was asked after walks that weren't moved. 94 tests.
- **Mistake (mine):** at 11:29 a tap on "आज वॉक नहीं" missed, because a voice note arrived and moved the buttons. That walk watch ran to the end and alerted the teammate's family account 4 times (11:30–11:34), then ended with "no answer". Lesson: re-take a screenshot after every bot reply before tapping, and check the webhook log that the tap arrived.
- Product gap found: a new reading from him doesn't stop family re-alerts for a *silence* alert (he's evidently responsive). To fix.

**11:05**: Phone test of 🆘: `/help` brought the button back (11:01:46), one tap → `sos` → Step Functions started and `AlertFamily` sent the alert (11:01:53). The run is waiting for the family account's tap; with no tap it re-alerts every 15 min, up to 4 times. Walk check-in not tried on the phone yet.

**11:00**: **"Silence is the alarm"** shipped and deployed, from the user's question "what if my grandfather is dizzy and can't use the bot?" and "what if BP rises on the walk?".
- 🆘 button always on screen (persistent reply keyboard): one tap → spoken "बैठ जाइए" + family alerted now.
- Walk check-in: after a 🟢/🟡 reading he is told to tap "🏠 लौट आया" when back, with warning signs to stop for. Not back by walk length (new onboarding question) + 20 min → "क्या आप ठीक हैं?" → 10 min silence → family.
- Missed check-in guard: a second daily schedule, 45 min after his walk time. No reading today → "क्या आप ठीक हैं?" → silence → family.
- Heard symptom: a voice note now waits 2 min for his button; silence → family. Only "नहीं" cancels. Dizziness ("चक्कर") added as a warning sign.
- Family messages now say *why* (SOS / not back from walk / missed check-in / symptom heard and no reply / still red).
- Live check on the demo channel (no phones messaged): `missed_checkin`, `walk_watch`, `confirm_symptom` all go silence → AskAreYouOk/AlertFamily → repeat → NoAnswer, SUCCEEDED. The existing tester profile got its guard schedule. 91 unit tests, 10 Playwright on the live URL pass.
- Honest limit, written in README: not fall detection; worst case family hears within walk length + 30 min.

**10:40**: **First real end-to-end run on a phone (team member's test, not an elder).** From the CloudWatch logs and Step Functions history: /start → consent → location → walk time → usual BP → family link (10:31–10:32); typed 164/96/78 → 🟡 R4, Hindi card + voice (10:34); symptom button → 🚨 (10:35): no family was linked yet, so Dhoop told him to call someone himself and closed the run. Family account linked at 10:37; a second 🚨 at 10:38 ran `Route → AlertFamily → FamilyResponded → Done`, and the family account tapped "Maine call kar liya" 28 s after the alert (10:38:56). *(Corrected at 11:05: the first version of this entry wrongly said the 10:35 run reached family.)* The morning-nudge schedule was created: `cron(45 5 * * ? *)`, Asia/Kolkata.
- Fix: **testers are counted apart from real elders.** `/test` marks a profile as a tester, and its counts go to `STATS/TEST`. The team's test profile was marked, and its counts moved out of the real tally, so the judge page shows only real elders.
- Fix: **"warmer walk" counts only for a real pre-walk check** (taken by his usual hour + 1, with the walk actually moved later). A 10 AM reading had been compared with the 6 AM forecast (+8 °C), which overstated the metric. 78 tests pass.

**10:32**: Hourly Bedrock check: still "Operation not allowed".

**Telegram live**: the user created @DhoopSubahBot and stored the token in SSM with `scripts/telegram-setup.ps1` (the token never entered chat or git). Webhook set with a secret header (requests without it get 403), commands registered, stack redeployed with the bot username for family links. getWebhookInfo: no errors, 0 pending. Next: the user sends /start to test the full flow on a real phone.

**09:32**: Hourly Bedrock check: still "Operation not allowed" (amazon.nova-lite-v1:0, ap-southeast-2). The Rekognition fallback keeps the photo path working.

**08:55**: Added voice notes: Telegram voice → S3 → Transcribe hi-IN → symptom phrases → confirm buttons → R1 emergency only on his tap. Verified live: a Polly-made test clip "आज सुबह से मेरे सीने में दर्द है" transcribed word for word in 6 s. 76 unit tests pass. Bedrock still blocked; hourly re-check is scheduled.

**08:45**: Whole loop deployed and verified live on AWS, except Bedrock (still "Operation not allowed" at 08:43) and the Telegram token (waiting for the user).
- Shipped: decision engine (rules R1–R6, 33 tests); reader (Bedrock JSON + schema check + retry + fallback model + Rekognition); Polly Kajal voice; Telegram bot (Hindi consent, location, walk time, usual BP, family link, photo check, symptoms, /delete); Step Functions follow-up (re-check → alert family → re-alert ×4 → ack); EventBridge Scheduler nudges; DynamoDB single table; S3 7-day photos; SSM secrets; CloudWatch dashboard + EMF metrics; judge page with morning strip and live escalation. 68 unit/flow tests pass.
- Live URL: https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/
- Verified live by curl: typed reading → real forecast → decision → Polly mp3; web escalation through all 8 states to ExecutionSucceeded.
- **Decision: Bedrock models are in-region** (`amazon.nova-lite-v1:0` → `amazon.nova-pro-v1:0`), not `apac.*`/`au.*` profiles, because cross-region profiles route to regions the org SCP denies.
- Playwright journey on the live URL (360 + 1280): **10/10 pass** after fixing a CSS bug (`display:flex` overrode `[hidden]`, so re-check buttons showed before Step Functions was waiting; the API correctly answered 409).
- Citations found and verified: Goyal 2018 (North India, +9.01 mmHg winter systolic), Fu 2018 (PLOS Med, ~197,000 cold-attributable deaths). Three-City figures marked [VERIFY].
- Photo path verified live with Bedrock blocked: a synthetic LCD image (smoke test only, not eval data) was read by Rekognition as 164/96/78, decided and spoken.
- Next: impeccable design pass; Telegram live once the token is in.

**08:10**: Clock started at 08:00. Repo created; first commit.
- **Region decision: ap-southeast-2 (Sydney).** Pre-flight at 02:40 found the AWS account's organisation policy (SCP) denies every region except Sydney; ap-south-1, us-east-1, us-west-2, ap-southeast-1 and eu-west-1 are all denied. In Sydney: Polly Kajal hi-IN neural (real audio generated), Transcribe, S3, Lambda, DynamoDB, Step Functions, EventBridge Scheduler, API Gateway v2, CloudFormation, SNS, SSM, Rekognition and Textract all answer. Details in `ARCHITECTURE.md` → Region.
- **Blocker: Bedrock Converse returns "Operation not allowed"** (new-account verification). Re-tested at 08:02 on apac.amazon.nova-lite-v1:0, au.anthropic.claude-haiku-4-5, global.amazon.nova-2-lite: still blocked. Retrying hourly. If still blocked at 12:00, the user contacts AWS (aws-verification@amazon.com or a free Account-and-billing Support case).
- **Decision:** the reader is built with a second AWS AI path (Rekognition DetectText) so the loop works end to end even while Bedrock is blocked. Bedrock stays the primary reader; the fallback is labelled in the app and logs.
- Next: decision engine + unit tests (offline), Bedrock reader, Polly voice, Telegram handlers, SAM template, first deploy.

## 19:58 IST: demo video, draft 1 (2:57)
- Website shots re-recorded in a clean headless Chromium at 1080p (`tools/film/site-shots.js`). The desktop recorder had grabbed the wrong windows (including a Telegram chat list); those takes were deleted unwatched.
- W1: Papa's real photo (he agreed to be on camera) on the live site → Bedrock `amazon.nova-lite-v1:0` read 147/106/92 → wait for the sun, walk moves 6 AM 10.4 °C → 8 AM 13.9 °C (+3.5 °C, today's Patna forecast).
- W2: proof moment in one take: 186/104 → real Step Functions run → re-check 184/102 → son's alert → "I called" → done (7 states).
- Added the expert-review segment (quotes word for word from the 17 Dec call → the rule each changed), at the user's request. Dropped the old dizzy clip: it shows the pre-review 2-minute confirm.
- `tools/film/cut.py` builds the cut, the burned-in captions and `docs/demo-script.md` from one edit list. Narration: Polly Kajal en-IN (AI voice, disclosed on the closing card and in the README).
- Reset our own network's `/api/try` daily counter once (41/40 used by testing); the cap itself is unchanged.
- Next: re-voice in a team member's voice; real-mornings numbers on the tally (Sun); optional fresh Telegram take of the new dizzy flow.

## 20:25 IST: demo video, draft 2 (2:49.8)
- Added a DweepLakhsa intro (title card, fade in) and outro ("धूप आने दीजिए", live URL, @DhoopSubahBot, team, AI-voice note, fade out).
- Removed the pauses: cards now fit their narration (`fit`), clip ends trimmed to the last line, lines within a segment chain instead of waiting. The one-take Step Functions shot stays unbroken; its waits are now narrated (task token, re-alerts up to 4 times). Longest silence is now about 0.9 s, apart from the 1.2 s closing fade (was 9.1 s).
- Consoles 15.0 s (rule: 15–25 s).

## 00:05 IST Fri 18 Dec: website makeover + safety audit
- Redesigned the judge page from the user's makeover brief, using the design skill. Product record is in `PRODUCT.md`. The user chose the "Inland Letter Card" direction on the decision page: blue letter stock, navy print, one saffron forecast stamp showing today's real 6 AM temperature, and a violet postmark that lands on the answer.
- Headline changed by the user to "A little sunlight. A little reassurance." / "थोड़ी धूप, थोड़ा सुकून।".
- The answer comes first, with separate SYS/DIA/PULSE fields and a "fix numbers" action that re-checks with typed values. There is one next action, a big voice button, and the forecast on one honest temperature scale with usual vs warmer times. The family loop is a timestamped Step Functions timeline with the retry limit and the unresolved outcome. AWS details sit in a separate "For judges" section with live values. Metrics show an honest pre-pilot state.
- States tested: photo (Bedrock 147/106/92), unreadable photo, network failure, daily limit, red + family alert + tap. 360/390/768/1024/1440 px, no overflow. Design detector clean.
- Finish reviewer: first pass "fix" (8 items), all resolved on the second pass, "ship".
- Safety audit `docs/safety-audit.md`:
  - evening "walk now" fixed (`R6_TOO_LATE`, uses the existing 16:00 limit);
  - the elder is no longer told the family "called"; he is told they *say* they called;
  - cards show one decimal, same as the chart.
  - Clinical open items listed for a physician.
- Tests: 129 unit; Playwright 10/10 live at 360 and 1280.
- Reset our own network's daily demo counter again (55/40 used by testing).

## 01:30 IST Fri 18 Dec: demo video v3 (2:54), from the user's video brief
- New Telegram take: Papa's real photo pasted into the bot on the tester profile, read live by Bedrock (147/106 · 92), Hindi card + voice note. Recorded with a new left-crop so the chat list is never captured. The previous Telegram reading clip used typed numbers, so it is no longer shown as a photo.
- New website takes on the redesigned site at 1080p, with a drawn cursor. Today's real forecast: 10.0 °C at 6:00, 12.7 °C after 8:00 (+2.7 °C); every number in the video comes from these recordings.
- Animated scenes (`tools/film/scenes.html`, recorded by `scene-rec.js`): hook with count-ups, sunrise intro, architecture flow drawn in sync with the narration, five feedback → risk → change cards, tally, close with QR.
- Honesty: waits that were cut are labelled on screen (7 s Telegram upload, 10 s site scroll, 10 s of the 20 s demo rest); nothing sped up; "tap ≠ call happened" said out loud; the no-answer outcome named; the gain called a forecast, not a health result.
- Captions sit in a band or beside the phone, never over the interface; `docs/demo-subtitles.srt` written. Loudness −16 LUFS.
- Safety bug found while recording: at night the bot could say "walk now". Fixed with a 5 AM earliest-walk bound, tested and deployed (36cdfaf).

## Fri 18 Dec, 16:30–17:50 IST: strict audit, then the hard fixes
- **Audit as an outside judge** found a real failure: at 06:45 a missed check-in follow-up died when Telegram timed out, and nobody was told. The person had no family linked either. 0 real mornings so far.
- **Alerts now survive failures** (83afa98): alarm first and talk second, three retries, "can't reach him" counts as silence, and an EventBridge safety net restarts any run that dies. Tested on live AWS at 16:57 with a throwaway profile: alert 6 s after a crash, 47 s for an unreachable elder. The test runs were then stopped.
- **Real numbers are trustworthy:** only elders who join by a one-time team link count (`scripts/pilot_link.py`). Visitors and testers are counted apart. The old mixed counters are no longer shown.
- **Benchmark, 64 drawn screens** (tilt, blur, glare, dark, far, noisy): full chain 63/64 exact, Rekognition alone 14/64. One confident misread, 151/105/80 read as 105/80. Fixed: three numbers or ask again. A fresh 64-screen holdout followed, because the first set was used to find the fault (result in the next entry).
- **Evidence corrected:** the 197,000-deaths figure is for 13.8 °C and warmer, so it did not fit our mornings. Now 47,800 (0.4–13.8 °C, 2015), 29,600 of them aged 70+, checked in the paper's Table 2. Three-City figure checked against its abstract.
- **Costs** from AWS's Sydney price list: about $0.008 a morning, 97% of it the voice.
- **Site:** photo button on the first screen of a 360 px phone, share card, favicon, real 404s, clear error for a bad hour.
- Tests: 169 unit. Website takes re-recorded on the new build for the video.
- Next: AWS console stills showing a Bedrock reading, video re-cut, README rewrite.

## Fri 18 Dec, 17:50 IST to evening: a better reader, and the numbers to prove it
- **The fresh test was bad news:** 55/64 exact and 9 confident misreads. One (177 read as 117) would have said "walk now". The earlier 63/64 was flattering.
- **Changed the reader.** Prompts helped only a little (8 → 12 of the 21 hardest). Five Bedrock vision models compared; Qwen3-VL 235B read 23/23 of the hard set at 1.7 s, in Sydney, so it is now first. Nova Lite and Rekognition run only if it is down. A weaker reader no longer guesses when the main one says it can't read.
- **Round 3, drawn after that:** 63/64 on the first run (110 read as 100, once). So every photo is now read twice in parallel and both must match. Re-run on all 192 drawn screens: 191 exact, 0 wrong, 1 asked again. Rekognition alone: 53. Both real photos exact, also live. Caveats in `eval/README.md`.
- Cost is now about $0.010 a morning (was $0.008).
- README rebuilt from the result files; costs and architecture updated.
- **Video v4:** adds the real failure and the two live break tests, the model comparison, and readable AWS console stills with a Bedrock reading. Captions no longer wrap early or cover the picture.
- Tests: 173 unit; Playwright 14/14 live at 360 and 1280 px.
- Open, needs the team: YouTube link, public repo, names in CONTRIBUTIONS, real mornings Sat and Sun.
- **Phone labels never under 13 px** (befaae7), deployed and live; the 4 layout tests pass on it. The other 10 browser tests weren't re-run (daily demo limit used up).

## Fri 18 Dec, 20:28 IST: family trial noted
- The team lead reports that their father and grandfather tried Dhoop and both responded very positively. Logged in `docs/user-research.md` and the README as a reported trial, not as quotes or pilot mornings.
- What the database shows: two real photos, both on the team's tester profile, so they never reached the public count. One other person joined on 17 Dec at 20:01 with no reading and no family linked.
- Next: their own words, and each of them joining by a pilot link from their own phone.
- **20:50, the grandfather's own words added** to the README, research log and video (new 6 s scene before the close, beside Papa's real photo). Labelled as passed on by family; one garbled word shown as "…". Video is now 2:57.5, -16 LUFS. `cut.py --only <ids>` re-renders single scenes. 173 unit tests pass.
- The grandfather agreed to his words being shown publicly without his name (team lead confirmed).

## Fri 18 Dec, 22:50–23:30 IST: an outside AI test found a real safety bug
- **Chest pain sent the wrong family alert on the website** ("BP out of range again, 132/84"). Two causes: the API didn't pass the symptom to Step Functions, and the son's phone had fixed text. Both fixed; the page now shows the alert the server wrote. The bot named the symptom, but its family alert never said 112: now it does, also for 🆘 and an unanswered symptom question.
- Also fixed: tappable 112, no 🆘 wording on the page, Stop/Play voice button, a bar that leads to the re-check, chest pain box above the buttons and cleared after each check, "Check the numbers" for typed errors, larger text, plain words for codes, a "close to 160/100" note on green answers. Full list: `docs/user-research.md`. Open question for a doctor: `docs/rules.md`.
- **Deployed and live (c081bba).** 183 unit tests pass. The chest pain run, the 159/99 note and the 300/20 message were checked on the live functions through AWS; the page itself at 360 and 1280 px with stand-in answers.
- **Not done:** 12 of 16 live browser tests could not run (HTTP 429, our network's 40 demo checks for today are used up; the 4 that need no check pass). Re-run after 05:30 IST on 19 Dec.
- Video: the test count on the tally now says 183. Its website clips were recorded before these page changes.

## Fri 18 Dec, late evening IST: a personal BP limit
- `/limit` in the bot lowers one person's "wait for warmth" line to 150/95 or 140/90 if his doctor said so; never above 160/100. Default unchanged. Why: `docs/rules.md`. 195 unit tests pass. The team lead confirmed the advice came from a doctor (informal; agreed to be quoted by role only; specialty not recorded). Quote added to the README, research log and the video's medical scene.
- **README scoring table rebuilt** so each criterion links to proof and a video time; new "What people changed" section; an unprovable claim about other BP apps softened. Numbers re-checked against the benchmark CSVs and test lists.

## Fri 18 Dec, 23:50 IST to Sat 00:20: labels, and a card for the first real morning
- **Every number is labelled Real, Test or Simulated** on the site, in the README and on the video's numbers scene. Lead line: 2 of 2 real BP photos; 191/192 is called "hard test screens".
- **"First real morning" card**, hidden until a pilot elder sends a morning reading *and* says yes to a new bot question (`/share` changes it). It shows date and time, BP level in words, advice, degrees warmer and whether he waited. Never his name or BP numbers. `/delete` removes it.
- **Counting bug fixed before any pilot data existed:** a reading at any hour counted as a "real morning". Now only 4 AM to noon.
- Not done: the elder's clip, own-voice narration, two outside testers, YouTube link, team names, public repo. 198 unit tests pass.

## Sat 19 Dec, after midnight IST: four alarms, live
- Four alarms and an email topic in `infra/template.yaml` (`ARCHITECTURE.md`, decision 13). 200 unit tests pass. Deployed with the team's OK (96abe7a). Tested at 01:15 by sending the live site one broken request: the error alarm fired about 90 seconds later and sent its alert to the topic. The email subscription still has to be confirmed by its owner.

## Sat 19 Dec: published
- This public history is a copy with two internal planning files removed. Dates, authors and messages are unchanged, but commit IDs differ from the ones quoted in this log and in the live page footer.
- Public repo: https://github.com/Lecrupus/dhoop. Video, unlisted: https://youtu.be/qZNOUY94fl8 (2:58, plays signed out, AI voice disclosed in YouTube's own setting).

## Sat 19 Dec, 18:40 IST: all browser tests pass
- **16 of 16 live browser tests pass** on version 96abe7a, at 360 and 1280 px, including the chest pain alert. This closes the 12 that couldn't run on Friday night.
- No pilot morning was recorded today, so "start 19 Dec" on the site and in the README now says the pilot is open with none recorded yet. The video still says they start on 19 December.
