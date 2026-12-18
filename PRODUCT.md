# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- **Elders (60+) in Bihar and North India with high BP**, on a cold winter morning, deciding whether to step out for their walk. They use Dhoop through the Telegram bot (@DhoopSubahBot): a photo of the BP machine in, a Hindi voice note out. Many read little English; some are dizzy or unwell when they use it.
- **Their family (son, daughter, grandchild)**, often in another city, who get Telegram alerts and tap "मैंने कॉल कर लिया" once they have called.
- **The website's audience (confirmed 17 Dec):** hackathon judges and curious families evaluating Dhoop. One public demo page, no sign-in, no personal data. Real elders and families stay on Telegram.

## Product Purpose
Tell an elder, out loud in Hindi, whether to walk now, wait for the sun, rest and re-check, or call 112, from one photo of a home BP machine plus the real hourly forecast; and keep alerting family until a human confirms. Success: warmer walks on high-BP mornings, no missed danger, no alert fatigue.

## Positioning
Not a BP logger. It answers one question, "is it safe to step into this cold right now?", in Hindi voice, and the loop does not close until a person confirms. AI only reads the numbers; fixed, medically reviewed rules decide.

## Operating Context
- Website = the judge demo: sample readings, typed numbers, or a photo upload; demo clock fixed at 6:00 AM; the forecast is today's real one; Step Functions runs are real with a 20 s wait instead of 15 min.
- After a photo is read, the answer shows first, with the read numbers and a "fix numbers" action that re-checks with corrected values (confirmed 17 Dec; same as the bot).
- APIs: `/api/config`, `/api/stats`, `/api/forecast`, `/api/try`, `/api/demo/{id}` (+ `/recheck`, `/ack`). Rate limit 40 checks per network per day.

## Capabilities and Constraints
- Stack: vanilla HTML/CSS/JS in `web/`, no build step, served by Lambda behind API Gateway (ap-southeast-2).
- Decision levels: green (walk), yellow (wait for the sun), red (rest, re-check), emergency (112), unreadable (send a new photo). Rule IDs and wording come from the backend.
- Safety: never medical advice; weather suitability is not medical clearance; the family's tap means someone says they called, not that a concern is resolved.
- Readers: Amazon Bedrock (Qwen3-VL, read twice, both must match; Nova Lite backup), Rekognition last. Voice: Polly Kajal (hi-IN).

## Brand Commitments
- Name: Dhoop / धूप. Bot: @DhoopSubahBot. Team: DweepLakhsa.
- Website headline: **"A little sunlight. A little reassurance."** with **"थोड़ी धूप, थोड़ा सुकून।"** underneath (changed by the user, 17 Dec evening). The bot's yellow answer "धूप आने दीजिए" is unchanged.
- Hindi-first, conversational Hindi; English as support.

## Evidence on Hand
- Real BP photo from a team member's father (consent to appear): 147/106/92, read exactly by Bedrock. `eval/photos/` (git-ignored).
- Expert review: recorded call with a 4th-year MBBS student, 17 Dec (`docs/user-research.md`), quotes word for word.
- Cited figures in README (Goyal et al. 2018; Fu et al. 2018).
- 173 automated tests. No real pilot morning recorded yet: until then, metrics are zero and must show an honest pre-pilot state. No testimonials, user counts or outcomes may be invented.

## Product Principles
1. One answer, one next action. The elder should never have to interpret a chart to know what to do.
2. AI reads; code decides; a human closes the loop. Show this, never blur it.
3. Real or labelled. Every simulated part (clock, waits, samples, phone mock-up) says so where it appears.
4. Technical detail is for judges and stays out of the elder's path.

## Accessibility & Inclusion
Elders with low vision and low English literacy: large Hindi type, 48 px+ touch targets, status never by colour alone, voice playback, WCAG 2.2 AA contrast, keyboard and screen-reader support, reduced motion honoured. Phone-first at 360 px.
