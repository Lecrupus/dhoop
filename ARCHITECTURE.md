# Dhoop: architecture

## The loop

```mermaid
flowchart LR
  EB[EventBridge Scheduler<br/>15 min before his walk] -->|"BP check kar lijiye"| TG((Telegram))
  TG -->|photo| APIGW[API Gateway HTTP API]
  APIGW --> WH[Lambda: webhook]
  WH -->|photo, 7-day expiry| S3[(S3)]
  WH -->|reads the screen| BR[Bedrock<br/>Nova Lite → Nova Pro]
  BR -.->|unavailable / unsure| RK[Rekognition DetectText]
  WH -->|Hindi voice note| TR[Transcribe hi-IN]
  WH -->|hourly temperature| OM[Open-Meteo]
  WH -->|rules R1–R6| DEC{{decide.py<br/>pure code}}
  DEC -->|Hindi| PO[Polly Kajal]
  PO --> TG
  WH <-->|his normal, readings, tokens| DB[(DynamoDB)]
  DEC -->|red / emergency / wait| SF[Step Functions<br/>follow-up]
  SF -->|waitForTaskToken| FL[Lambda: flow]
  FL -->|"ask for re-check" / "alert family"| TG
  TG -->|new photo or "Maine call kar liya"| WH
  WH -->|SendTaskSuccess| SF
  WH & FL --> CW[CloudWatch<br/>logs + EMF metrics + dashboard]
```

## Region

**Everything runs in ap-southeast-2 (Sydney).** The build guide's default is ap-south-1 (Mumbai), but this AWS account belongs to an organisation whose service control policy denies every other region. The pre-flight at 02:40 IST on 17 Dec found explicit denies in ap-south-1, us-east-1, us-west-2, ap-southeast-1 and eu-west-1, and every service Dhoop needs working in Sydney.

- **Latency:** Bihar → Sydney adds roughly half a second per round trip. A voice reply on Telegram takes several seconds anyway, so users don't notice.
- **Bedrock models are in-region:** `amazon.nova-lite-v1:0`, then `amazon.nova-pro-v1:0`, both ON_DEMAND in Sydney. We avoid cross-region inference profiles (`apac.*`, `global.*`) because they route to regions the organisation policy may deny.
- **Data residency:** nothing personal is stored beyond a city-level location and BP numbers; see Privacy below.

## Each AWS service is a verb

| Service | Its job | Where |
|---|---|---|
| **Amazon Bedrock** (Converse, vision) | *reads* the BP machine's screen into schema-checked JSON with a confidence | `backend/dhoop/reader.py` |
| **Amazon Rekognition** DetectText | *reads* as a fallback when Bedrock is unavailable or unsure | `reader.py` |
| **Amazon Transcribe** (hi-IN) | *hears* a Hindi voice note ("seene mein dard hai"); code spots warning symptoms and he confirms with a button | `symptoms.py`, `bot.py` → `_hear` |
| **AWS Lambda** (arm64, Python 3.12) | *decides*, with plain rules, never AI | `decide.py`, `handlers.py` |
| **Amazon Polly** (Kajal, neural, hi-IN) | *speaks* the decision in Hindi | `voice.py` |
| **AWS Step Functions** (Standard) | *follows up and escalates* until a human confirms | `infra/followup.asl.json` |
| **Amazon EventBridge Scheduler** | *wakes* him 15 min before his walk | `bot.py` → `_schedule_nudge` |
| **Amazon DynamoDB** | *remembers* his normal BP, readings and pending task tokens | `store.py` |
| **Amazon S3** | *holds* photos for 7 days, then deletes them | template `PhotoBucket` |
| **Amazon API Gateway** (HTTP API) | *receives* Telegram updates and serves the judge page | template `Api` |
| **AWS Systems Manager** Parameter Store | *keeps* the bot token and webhook secret out of code | template + `handlers.py` |
| **Amazon CloudWatch** | *records* every decision (structured logs, EMF metric, dashboard) | `pipeline.log` |
| **AWS SAM / CloudFormation** | *deploys* all of it in one command | `infra/template.yaml`, `scripts/deploy.sh` |

## Design decisions and the alternatives we rejected

1. **AI reads; code decides.** Bedrock only turns pixels into three numbers. Safety advice comes from rules a reviewer can read and test. *Rejected:* asking the model "is it safe to walk?". It would be untestable, could vary run to run, and would risk medical-sounding advice.
2. **Wait for a human with `waitForTaskToken`.** A red reading starts a Standard workflow. It pauses with a task token until he sends a new photo, then pauses again until a family member taps "Maine call kar liya". The webhook returns the token with `SendTaskSuccess`. A timeout re-alerts, up to 4 times. *Rejected:* polling DynamoDB on a timer, which costs more, is harder to see in the console, and is easy to get subtly wrong. *Rejected:* SNS SMS, because elders and their families already use Telegram, and SMS can't carry a button back.
3. **Idempotent webhook.** Telegram retries webhooks. Each `update_id` is written to DynamoDB with a conditional put and a 1-day TTL. A duplicate is ignored, so a retry never double-alerts the family.
4. **Never guess a digit.** The reader asks for JSON with `confidence` and a `problem` field. The schema is validated, a bad reply is retried once, then the fallback model is tried, then Rekognition. Below 0.80 confidence, or impossible numbers, he's asked for a new photo or to type the numbers. *Rejected:* best-effort parsing of free text.
5. **In-region models only** (see Region).
6. **Pseudonymous keys.** People are keyed by a salted SHA-256 of their Telegram ID. The chat ID is kept as an attribute, because we must reply to it. Location is rounded to 0.1° (about 10 km).
7. **Heard symptoms are confirmed, never acted on directly.** Transcribe can mishear, and "dard nahi hai" contains "dard". A voice note only produces buttons ("हाँ: सीने में दर्द" / "नहीं"); his tap triggers R1. *Rejected:* auto-escalating on a keyword match, which would cause false family alarms, and asking an LLM to judge negation, which would put AI in the safety decision.
8. **The judge demo runs the production code.** `/api/try` calls the same `pipeline.run_check` as the bot. Its escalation is a real Step Functions execution on a shorter clock (20 s instead of 15 min), labelled in the UI.
9. **Silence is the alarm.** Every question to the elder (re-check photo, "did you get back from the walk?", "are you OK?", "do you have this symptom?") is a `waitForTaskToken` state, and its `States.Timeout` catch goes to `AlertFamily`. The person who most needs help is the one least able to answer, so no answer is treated as "help", and only an explicit tap ("👍 मैं ठीक हूँ", "🏠 लौट आया", "नहीं") ends a watch. A new reading or 🆘 releases any open question first (`SendTaskSuccess` with `released`), so a stale question can never alert family later. *Rejected:* only alerting on what he reports (fails exactly when he is dizzy); a smartwatch (none of our users own one, and it adds a phone app to install); phoning him through Amazon Connect (more cost and setup than 3 days allow; a good next step).

## Privacy and safety

- Consent comes first, in Hindi; declining stores nothing. Family members consent separately through a one-time link that expires in 2 days.
- Stored: BP numbers, time, city-level location, walk time, optional usual BP. No names.
- Photos are deleted after 7 days by an S3 lifecycle rule. `/delete` erases every item.
- No medicine talk (a unit test enforces it). Emergency symptoms → "call 112 now" and an immediate family alert.

## Judge Q&A

- **Why not let the LLM decide?** Because a 70-year-old's walk on a 7 °C morning is a safety call. Rules are reviewable, tested (33 tests) and identical every time. The AI does what code can't: read a photo of any ₹1,200 BP machine.
- **What if Bedrock is down or unsure?** It falls back to the second model, then Rekognition, then asks for a retake or typed numbers. The path used is logged and shown.
- **What if the family never answers?** It re-alerts every 15 minutes, up to 4 times, then tells the elder to call someone himself, and to call 112 if he has symptoms.
- **What does it cost?** See [`docs/cost.md`](docs/cost.md).
- **How do you know it reads correctly?** See the accuracy test in [`eval/`](eval/) (Bedrock vs human-read truth on real photos).
