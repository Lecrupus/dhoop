# Dhoop: "Papa, dhoop aane dijiye"

**One photo of his BP machine on a cold morning, and he hears in Hindi whether to walk now, wait for the sun, or rest. If it's dangerous, his family is alerted until someone calls him.**

**Live (no login):** https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/ · **Video (2:50):** [ADD LINK] · **Blog:** [ADD LINK] · Winter Hacks 2026 · Team DweepLakhsa

![signature screen: the morning strip](docs/img/hero.png) `[ADD SCREENSHOT]`

## Judge this in 90 seconds
1. Open https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/ and tap **Try it now**.
2. Tap **164/96 (high)**. Hear the Hindi voice, and watch the morning strip move his walk to the first warm hour (today's real forecast).
3. Tap **186/104 (very high)**. A real AWS Step Functions run asks for a re-check, alerts the family phone and waits until you tap **मैंने कॉल कर लिया**.
4. Open **How AWS powers this** to see each call: model ID, latency, and the rule that decided.

## Criteria map
| Criterion | Evidence |
|---|---|
| Idea & impact | A 60-plus man in Bihar at 5:50 AM in a cold wave; cited winter-BP and cold-mortality figures; real elders' mornings, Fri–Sun (live tiles on the page) |
| Built on AWS | Bedrock reads, Polly speaks, Step Functions escalates, EventBridge wakes, DynamoDB remembers, CloudWatch records; consoles at video 2:00–2:25 |
| Design & usability | Zero-login demo, phone-first, Hindi voice and toggle, morning strip as the signature visual |
| Execution | 126 unit and flow tests + 10 Playwright on the live URL , one-command IaC deploy, real Step Functions demo, labelled fallbacks |
| Demo video | [ADD LINK] |

## The problem
**Who:** a 60-plus man in Bihar with high BP, at 5:50 AM in a 7 °C cold wave, tying his shoes for the walk he has taken every morning for 20 years.

- In North India, systolic BP was **9 mmHg higher in winter than in summer** (978 adults; hypertension prevalence 23.7% vs 10.1%) ([Goyal et al., Indian Heart J 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6034019)).
- In India, about **197,000 deaths** from stroke, heart disease and respiratory disease at ages 30–69 in 2015 were attributable to **moderately cold** temperature ([Fu et al., PLOS Medicine 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6057641)).
- BP apps store numbers, need a Bluetooth machine and assume English. None answers his one question, *is it safe to step into this cold right now?*, out loud in Hindi.

What the elders who used it said: [ADD: word-for-word quotes, with permission, Sun 20 Dec]

## What it does: the loop
- **Wake:** EventBridge Scheduler sends "BP check kar lijiye 🙏" 15 min before his usual walk.
- **Measure:** he sends a photo of the BP screen (or a Hindi voice note about how he feels: Transcribe hears it, and he confirms any warning symptom by button). Bedrock reads systolic, diastolic and pulse as JSON with a confidence; if unsure, it asks for a retake. Nothing is guessed.
- **Decide:** plain code, not AI. ISH 2020 bands + warning symptoms + today's hourly temperature + his own normal → 🟢 walk now / 🟡 wait for the sun until HH:00 / 🔴 rest and re-measure / 🚨 call 112. See [docs/rules.md](docs/rules.md).
- **Act:** a Hindi voice reply (Polly, Kajal) and a colour card.
- **Verify:** 🔴 → re-check in 15 min → still red, or no photo → family alerted, re-alerted every 15 min until someone taps "Maine call kar liya".

### Silence is the alarm
A dizzy 75-year-old can't read a card or type. Dhoop never needs him to be well enough to use it:
- **🆘 button, always on screen.** One tap, nothing to read: Dhoop says "बैठ जाइए, मैं परिवार को बता रही हूँ" and alerts family now.
- **On the walk.** He can't measure BP outdoors, so the walk is watched instead: "लौटकर 🏠 लौट आया दबाइए; रास्ते में चक्कर, सीने में दर्द या साँस फूले तो रुकिए, बैठिए, 🆘 दबाइए." Not back by his walk length + 20 min → "क्या आप ठीक हैं?" → no answer in 10 min → his son: "पापा 9 बजे वॉक पर गए थे और अब तक लौटकर नहीं बताया."
- **Missed morning.** 45 min after his usual walk time with no reading today → "क्या आप ठीक हैं?" → silence → family.
- **A heard symptom.** A voice note (or typed text) with "सीने में दर्द" or "चक्कर" asks him to confirm by button; only an explicit "नहीं" cancels. No answer in 3 min → family. Chest pain, breathlessness, cold sweat or vomiting → "call 112"; dizziness or fever alone → "sit down, no walk" and family is told (thresholds reviewed by a medical student, see `docs/rules.md`).

- **No crying wolf.** If family is being reminded only because he went quiet, any reply from him (a message, a photo, "मैं ठीक हूँ") ends the reminders and tells them "उन्होंने जवाब दे दिया". Red BP, 🆘 and symptom alerts keep repeating until a family member taps "मैंने कॉल कर लिया". (Our medical reviewer's condition for trusting it: "as long as it avoids alert fatigue".)

Each of these is a Step Functions `waitForTaskToken` state whose **timeout** is the alarm. **Honest limit:** this is not fall detection. In the worst case (he collapses right after a normal reading) family hears within his walk length + 30 min, or 45 min + 10 min after a missed check-in.

## Where AWS fits
| Service | Its job in the story | In the video | In the code |
|---|---|---|---|
| Amazon Bedrock (Nova Lite → Nova Pro) | reads the BP machine | [ADD time] | `backend/dhoop/reader.py` |
| Amazon Rekognition | fallback reader: acts only if it finds all three numbers, otherwise asks him to type them | | `reader.py` |
| Amazon Transcribe (hi-IN) | hears a Hindi voice note for warning symptoms (he confirms by button) | | `backend/dhoop/symptoms.py` |
| AWS Lambda | decides (rules R1–R6) | | `backend/dhoop/decide.py` |
| Amazon Polly (Kajal, hi-IN) | speaks Hindi | | `backend/dhoop/voice.py` |
| AWS Step Functions | re-checks and escalates until a human confirms | | `infra/followup.asl.json` |
| Amazon EventBridge Scheduler | wakes him before his walk | | `backend/dhoop/bot.py` |
| Amazon DynamoDB | remembers his normal BP and pending tokens | | `backend/dhoop/store.py` |
| Amazon S3 | holds photos for 7 days | | `infra/template.yaml` |
| API Gateway, SSM, CloudWatch, SAM | receive, keep secrets, record, deploy | | `infra/template.yaml` |

Architecture, decisions and rejected alternatives: [ARCHITECTURE.md](ARCHITECTURE.md). Region: ap-southeast-2 (the account's organisation policy denies other regions).

## What's real, what's simulated
| Part | Status |
|---|---|
| Weather | Real: today's hourly forecast (Open-Meteo) |
| Decision, voice, escalation | Real: the same AWS code for the bot and the judge page |
| Judge-page clock | Simulated: 6:00 AM, and 20 s instead of 15 min (labelled) |
| Judge-page sample readings | Sample numbers (labelled); real team photos [ADD when taken] |
| Elders' mornings | Real: [ADD METRIC] elders, [ADD METRIC] mornings, Fri 18 – Sun 20 Dec, with consent |
| Reading accuracy | [ADD METRIC] exact on [ADD METRIC] real photos (see eval/) |

## Engineering
131 tests (`python -m pytest`) + 10 Playwright tests on the live URL at 360 and 1280 px (`npx playwright test`) · IaC: `scripts/deploy.sh` (SAM via CloudFormation) · least-privilege IAM per function · cost: [docs/cost.md](docs/cost.md) · teardown: [TEARDOWN.md](TEARDOWN.md) · build log: [PROGRESS.md](PROGRESS.md)

## Built with
**AI tools:** Claude Code (Claude Opus 5.5) wrote most of the code with the team; skills: hackathon-playbook, impeccable [ADD others used]. The Hindi voice in the product is Amazon Polly. **Video:** narration is an AI voice (Amazon Polly, Kajal en-IN), disclosed on the closing frame; the Hindi answers are Dhoop's own Polly output. The cut is built by `tools/film/cut.py` (script `docs/demo-script.md`, subtitles `docs/demo-subtitles.srt`); time cut from recordings is labelled on screen, nothing is sped up.
**Third-party:** see [THIRD_PARTY.md](THIRD_PARTY.md).

## Team
[ADD names, roles]: see [CONTRIBUTIONS.md](CONTRIBUTIONS.md)

> धूप डॉक्टर नहीं है। Dhoop is not a doctor and never gives medicine advice. Chest pain, breathlessness or one-sided weakness: call 112.
