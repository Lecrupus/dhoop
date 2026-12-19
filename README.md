# Dhoop · धूप: a little sunlight, a little reassurance

**On a cold morning, Papa sends one photo of his BP machine and hears, in Hindi, whether to walk now, wait for the sun, or rest. If the numbers are dangerous, his family is alerted, up to four times, until someone answers.**

**Where it stands:** 2 of 2 real BP photos read correctly `Real` · Family trial: 2 people tried it. Pilot open, no morning recorded yet `Real` · 191 of 192 hard test screens read exactly, none wrong `Test`

**Live, no login:** https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/ · **Telegram:** [@DhoopSubahBot](https://t.me/DhoopSubahBot) · **Video (2:58):** https://youtu.be/qZNOUY94fl8 · Winter Hacks 2026 · Team DweepLakhsa

![Dhoop's answer for 164/96: wait for the sun, walk after 8:00 at 12.7 °C, with the morning's hourly temperatures](docs/img/hero.png)

## Judge this in 90 seconds
1. Open the [live page](https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com/) and tap **164/96**. Hear the Hindi answer, and see the walk move to the first warm hour of today's real forecast.
2. Tap **186/104**. A real AWS Step Functions run rests, asks for a re-check and alerts the son's phone. Tap **मैंने कॉल कर लिया** to close it.
3. Try **BP मशीन की फ़ोटो लें** with any photo of a BP screen. Amazon Bedrock reads it. If it isn't sure, it asks again.
4. Scroll to **For judges** to see each AWS call from your check: model, rule and time taken.

## The criteria, and where to check each one

| Criterion | What we'd point to | Check it | Video |
|---|---|---|---|
| **Idea and impact** | One man, one cold morning, one decision. Cited figures for mornings as cold as his. Five rules changed after a medical student's review, one after a doctor's advice | [The problem](#the-problem) · [What people changed](#what-people-changed) | 0:00, 1:57, 2:40 |
| **Built on AWS** | Take Bedrock away and the photo stops working: plain OCR read 53 of 192 hard screens, Dhoop 191. Step Functions waits for a person; EventBridge restarts a run that dies | [The comparison](#does-bedrock-earn-its-place) · [Each service's job](#where-aws-fits) | 0:25, 0:55, 1:35, 2:09 |
| **Design and usability** | No login. Hindi first, spoken aloud. One answer, one next step, and numbers he can correct | Steps 1 to 3 above, on a phone | 0:18, 0:39 |
| **Execution** | 200 unit tests and 16 browser checks against the live site. It failed once for real, so we fixed it and then broke it on purpose | [Silence is the alarm](#silence-is-the-alarm) · [tests/](tests/) · [safety audit](docs/safety-audit.md) | 1:19 |
| **Demo video** | A real photo read live, a real Step Functions run and real AWS consoles. Nothing sped up; every cut is labelled | [Watch](https://youtu.be/qZNOUY94fl8) · [script](docs/demo-script.md) | all |

## The problem
A man over 60 in Bihar with high BP ties his shoes at 5:50 AM for the walk he takes every morning. It is 7 to 10 °C outside.

- **Cold raises his BP.** In 978 adults measured in all four seasons in Ludhiana, systolic BP averaged **9 mmHg higher in winter** than in summer ([Goyal 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6034019)). In 8,801 people over 65 in France it was 8 mmHg higher on the coldest days than on the warmest ([Alpérovitch 2009](https://pubmed.ncbi.nlm.nih.gov/19139327/)).
- **Mornings this cold carry risk, most of all for the old.** In India in 2015, **47,800 deaths** were attributable to temperatures of 0.4–13.8 °C, and **29,600 of them were people aged 70 or over** ([Fu 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6057641), Table 2).
- **His BP machine shows three numbers and no answer.** We know of no BP app that tells him, out loud in Hindi, whether to step out into this cold.

We don't claim that a later walk prevents illness; nobody has measured that. Dhoop makes the careful choice the easy one.

## What it does
| | |
|---|---|
| **Remind** | A message and voice note 15 minutes before his usual walk |
| **Read** | He sends a photo. Bedrock returns systolic, diastolic and pulse. It reads every photo twice; both must match, or it asks again |
| **Decide** | Fixed rules, not AI: BP bands, warning signs, his usual BP and the hourly forecast ([docs/rules.md](docs/rules.md)) |
| **Speak** | A Hindi voice note: 🟢 walk now · 🟡 wait for the sun · 🔴 rest and re-check · 🚨 call 112 |
| **Follow up** | Still high, or no reply → family alerted every 15 minutes, up to 4 times, until someone taps "I called". If nobody does, he is told to call someone himself |

### Silence is the alarm
A dizzy 75-year-old can't read a card. So every question Dhoop asks has a timer, and silence alerts his family: a missed morning check, not coming back from the walk, or a symptom he mentioned and didn't confirm. A 🆘 button is always on screen. If he was only quiet and then replies, the reminders stop.

**It failed for real, so we rebuilt it.** On 18 Dec at 06:45, Telegram timed out while asking someone "are you OK?" after a missed check-in. The follow-up died and nobody was told. We fixed that and six related gaps, then broke it on purpose on live AWS:

| What we broke | What happened |
|---|---|
| A run that crashes | EventBridge saw the dead run and restarted it as a family alert, sent **6 seconds** after the crash |
| An elder Telegram can't reach | Four tries, then "unreachable" counted as silence: family alert after **47 seconds** |

Details: [docs/safety-audit.md](docs/safety-audit.md). **Limits:** this is not fall detection, and it needs a linked family member and a working phone.

## What people changed
| Who or what | What we heard or saw | What Dhoop does now |
|---|---|---|
| The team lead, about their grandfather | "when my grandfather feels dizzy he will not be able to see the bot's interface, what then" | Silence alerts the family; one 🆘 button, nothing to read |
| A 4th-year medical student | Dizziness alone isn't 112; a resting pulse over 100 is a warning; give an elder 3 minutes to answer | All three are rules now, with two more changes |
| A doctor | 160/100 is a reasonable default; make it adjustable | `/limit` lowers one person's line, never above 160/100 |
| An AI tester (not a person) on the live site | Chest pain sent the family a message about BP | The alert names the symptom and says 112 |
| A real failure, 18 Dec, 06:45 | Telegram timed out and a follow-up died in silence | A dead run becomes a family alert |

Sources, exact words and limits: [docs/user-research.md](docs/user-research.md), [docs/safety-audit.md](docs/safety-audit.md).

## Does Bedrock earn its place?
We drew BP screens with tilt, glare, blur, darkness, distance and noise, and gave the same 64 to each reader.

| Reader | All three numbers exact | Wrong but confident | Asked again |
|---|---|---|---|
| **Dhoop** (Qwen3-VL on Bedrock, read twice) | 64/64 | 0 | 0 |
| Nova Lite on Bedrock, alone | 59/64 | 2 | 3 |
| Nova Pro on Bedrock, alone | 58/64 | 6 | 0 |
| Amazon Rekognition (plain OCR), alone | 16/64 | 0 | 48 |

**Over all three rounds, 192 screens: Dhoop read 191 exactly, got 0 wrong, and asked again once. Plain OCR read 53.**

The rounds changed the product, so here is what each one taught us:
1. A blurred 151/105 came back as a confident "105/80": the top row was lost. Now it needs three numbers, or it asks again.
2. Nova read 7 as 1 (177 became 117, "walk now"). We tried five vision models on the hardest screens and moved to Qwen3-VL on Bedrock.
3. Qwen once read 110 as 100. Now every photo is read twice at the same moment, and both readings must match. The totals above are for this final version.

These are drawings, not photos. On our 2 **real** photos Dhoop read 2 exactly and plain OCR read 0; two is too few to prove accuracy. Data, code and every misread: [eval/](eval/).

## Where AWS fits
| Service | Its job | Code |
|---|---|---|
| **Amazon Bedrock** (Qwen3-VL; Nova Lite if it is down) | reads the BP screen, twice | `backend/dhoop/reader.py` |
| **Amazon Polly** (Kajal) | speaks Hindi | `voice.py` |
| **AWS Step Functions** | waits for a person, re-checks, alerts family | `infra/followup.asl.json` |
| **Amazon EventBridge** | sends the morning reminder, notices a missed check-in, restarts a run that dies | `bot.py`, `flow.py` |
| **AWS Lambda** | applies the rules | `decide.py` |
| **Amazon DynamoDB** | remembers readings and who is waiting on whom | `store.py` |
| **Amazon Transcribe** | hears a Hindi voice note for warning signs, which he confirms by button | `symptoms.py` |
| **Amazon Rekognition** | last-resort reader | `reader.py` |
| S3, API Gateway, SSM, CloudWatch | photos (deleted after 7 days), web access, secrets, decision log and alarms | `infra/template.yaml` |

**About 1 US cent per elder per morning, mostly the voice** ([docs/cost.md](docs/cost.md)). Design choices and what we rejected: [ARCHITECTURE.md](ARCHITECTURE.md).

### From pilot to production
Dhoop is deployed and ready for a small pilot. This is what stands between that and many families.

| | Today | Next |
|---|---|---|
| **Load** | About 50 photos a minute, calculated from our Bedrock quota and not load tested. The account also runs at most 10 Lambda calls at once | A queue (SQS) in front for the 6 AM rush, higher quotas, then a load test |
| **Errors** | Retries, backup readers, dead runs restarted, repeated messages ignored. Four alarms email the team: a dead run, any error, throttling, or a day without reminders | A written on-call guide |
| **Cost** | About 1 US cent per elder per morning, estimated | Reuse voice clips; voice is about 80% of it |
| **Safety** | Fixed rules, informally reviewed by a medical student; one limit checked with a doctor | A full clinical review |

## What's real, what's a test, what's simulated
Every number on the site and here carries one of three labels.

| Label | What | Status |
|---|---|---|
| **Real** | BP photos | 2 of 2 read correctly. Two is too few to prove accuracy |
| **Real** | Family trial | 2 people tried it: the team lead's father and grandfather. The grandfather, passed on by the team lead: *"मुझे वो … बॉट बहुत पसंद आया!"* ("I really liked that bot!"). Informal, and not counted as pilot mornings ([full note](docs/user-research.md)) |
| **Real** | Pilot mornings | Open, none recorded yet. Only consenting elders who joined by a one-time team link count, and only readings taken in the morning. The first one appears on the site by itself if he agrees to show it, without his name or BP numbers |
| **Real** | Medical advice | One recorded call with a 4th-year MBBS student, and a doctor on the 160/100 limit: *"a solid middle ground—just make the cutoff adjustable per user if a doctor wants it lower"*. We did. Passed on by the team lead; informal, not clinical validation ([notes](docs/user-research.md)) |
| **Real** | Photo reading, rules, Hindi voice, alerts, weather | The same AWS code for the website and the bot; today's Open-Meteo forecast |
| **Test** | 191 of 192 hard test screens | Drawn by us, not photos, and also used to improve the reader ([how](eval/README.md)) |
| **Test** | 200 unit tests, 16 browser checks | Plus failures we caused on purpose on live AWS |
| **Test** | Sample readings on the website | Typed numbers |
| **Simulated** | Website clock and waits | 6:00 AM, and 20 seconds instead of 15 minutes |
| **Simulated** | The son's phone on the website | A mock-up showing the real alert text |

### Pilot rules, written before the first result
Committed at midnight on 19 Dec, when the pilot had no readings, so the results can't shape the rules.

- **Who counts:** consenting elders who joined by a one-time team link. Not us, not testers, not visitors.
- **What counts as a real morning:** one per person per day, from a reading sent between 4 AM and noon.
- **The question we're asking:** when Dhoop says "wait for the sun", does he wait? We ask him afterwards and count both answers.
- **What we'll report, good or bad:** mornings, photos read wrongly or asked for again, times told to wait, times he waited, times he didn't.
- **What it can't show:** a few people over two days can't prove better health. "Warmer" is a forecast difference.

## Run it
```bash
pip install boto3 pytest moto pyyaml && python -m pytest tests/unit     # 200 tests, no AWS needed
bash scripts/deploy.sh                                                  # one command, AWS SAM
npm install && npx playwright test                                      # browser tests on the live URL
```
Least-privilege IAM per function · [teardown](TEARDOWN.md) · [build log](PROGRESS.md) · [credits](THIRD_PARTY.md)

## Built with
**AI tools:** Claude Code (Claude Opus 5.5) wrote most of the code with the team, using the hackathon-playbook and impeccable skills. The video's narration is an AI voice (Amazon Polly), disclosed on screen. Bedrock, Polly, Transcribe and Rekognition run inside the product.

## Team
DweepLakhsa · [who built what](CONTRIBUTIONS.md)

> धूप डॉक्टर नहीं है। Dhoop is not a doctor and never talks about medicine. Chest pain, breathlessness or weakness on one side: call 112.
