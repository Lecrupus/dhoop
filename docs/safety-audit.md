# Safety and consistency audit of the decision engine (17 Dec 2026)

Scope: `backend/dhoop/decide.py`, `flow.py`, `reader.py`, `infra/followup.asl.json`, and the judge page. Done before re-cutting the demo video, so the video shows nothing the code does not do.

**Ground rules.** No new medical thresholds were invented. Changes below either use constants that already existed or fix wording. Every clinical threshold is still the set in `docs/rules.md`. That set was reviewed informally by a 4th-year MBBS student on 17 Dec (`docs/user-research.md`). It is **not** clinically validated or approved by a licensed physician.

## Fixed

| # | Finding | Why it matters | Fix | Test |
|---|---|---|---|---|
| 1 | With BP in range and ≥ 10 °C, R6 said "walk now" at any hour, even 7 PM. R4 already stopped suggesting walks at or after `LAST_WALK_HOUR` (16:00); R5/R6 did not. | It suggested an outdoor walk on a cold evening, and was inconsistent with the rule every other branch follows. | New `R6_TOO_LATE` (yellow): "आज की वॉक का समय निकल गया", walk indoors, check again tomorrow. Uses the existing 16:00 constant. | `test_no_walk_now_after_the_last_walk_hour…`, `test_afternoon_before_the_last_walk_hour…` |
| 1b | Found while preparing the video (00:10 IST): at night, R4/R5/R6 could say "walk now" (or "walk now, gently" for grade 2), because a mild midnight (12.4 °C) passed the warmth checks. | Real elders start at 6 AM; a night-time "walk now" is plainly wrong. | New `FIRST_WALK_HOUR = 5`, a time-of-day bound like the existing 16:00 one, not a clinical threshold (the page's forecast strip already starts at 5). Before 05:00 the answer is "अभी रात है, सुबह होने दीजिए" with the first warm morning hour. | `test_never_walk_now_at_night…` (2 cases) |
| 2 | After the family taps "मैंने कॉल कर लिया", the bot told the elder "आपके परिवार ने … फ़ोन किया है" ("your family has called"). | A tap proves only that a relative pressed a button, not that a call took place. | Now: "…बताया है कि उन्होंने फ़ोन किया। फ़ोन न आया हो तो ख़ुद उन्हें फ़ोन कीजिए।" | wording; covered by existing flow tests |
| 3 | Written cards rounded the walk temperature ("14°") while the chart and postmark showed 13.9°. | Inconsistent numbers on one screen. | Cards show one decimal; spoken Hindi keeps whole degrees for listening. | `test_card_shows_the_same_decimal…` |
| 4 | The web demo said "Family confirmed the call". | Same issue as #2. | Now "Family tapped 'I called' (that means someone says they called, not that he is fine)". | e2e `Family tapped` |

### Found on 18 Dec, after a real failure

At 06:45 IST Telegram timed out while asking a user "are you OK?" after a missed check-in. The workflow caught only `States.Timeout`, so the run failed and nobody was told. Looking for the same weakness elsewhere found six more. Tests: `tests/unit/test_failures.py`.

| Finding | Fix |
|---|---|
| Any error in a "wait for him" step ended the run | Three retries with back-off; if he still can't be reached, that counts as silence and family is alerted, told truthfully that the message did not reach him |
| A run that dies for any other reason was silent | An EventBridge rule on failed or timed-out runs starts `RescueFn`, which restarts it as a family alert (twice), then messages family directly |
| 🆘, symptoms and red readings sent a Telegram message before starting the follow-up | Alarm first, talk second |
| One relative blocking the bot stopped the others being told | Each is messaged separately; if nobody got it, the step is retried |
| Telegram refusing an old button tap discarded the tap, even 🆘 | The refusal is logged and ignored |
| The symptom question said "2 minutes" while the timer was 3 | Text corrected |
| With no family linked, it still promised to tell them | It says nobody is linked and how to add someone |

**Tested on live AWS, 18 Dec 16:57 IST**, with a throwaway test profile: a run made to crash was restarted and its family alert sent about 6 s later; an elder Telegram could not reach led to a family alert after 47 s.

## Checked, behaving as intended

| Area | What the code does |
|---|---|
| Severe high (≥ 180/110) | R2 red: no walk, rest 15 min, re-measure. Still out of range or no reply → family alerted, up to 4 times. |
| Warning symptoms | R1 beats everything, any BP. Chest pain, breathlessness, one-sided weakness, slurred speech, sudden severe headache, vision loss, confusion, fainting, cold sweat, vomiting → 112 + family. Dizziness, fever, irregular-beat icon alone → sit down, no walk, family told (R1B). |
| Grade 2 high (160–179 / 100–109), fast resting pulse 101–120 | R4 yellow: walk only once ≥ 12 °C, "only if you feel completely fine, otherwise skip today". No warm hour before 16:00 → no outdoor walk. |
| Low BP (< 90) or pulse < 50 / > 120 | R3 red, same as R2. |
| Incomplete or wrong photo reading | Bedrock output is schema-checked; implausible numbers are rejected; Rekognition fallback acts only when it finds all 3 numbers; otherwise "send a new photo / type the numbers". The page and the bot show the read numbers with a "fix numbers" action. |
| Weather missing | `+NO_WEATHER` yellow: no walk time is given. |
| Family never taps | After 4 alerts → `NoAnswer`: the elder is told to call someone himself, and 112 if chest pain, breathlessness or dizziness. The run ends unresolved; it does not loop for ever. |
| Elder goes silent | "Are you OK?" times out → family alerted (silence is the alarm). A reply from him ends silence-only alerts (alert fatigue, reviewer's point). |
| Demo vs real timers | Demo: rest 20 s (real 15 min), family re-alert 60 s (real 15 min), symptom confirm 30 s (real 3 min). Every demo message carries "🎬 डेमो टाइमर"; the page labels it. |

## Open: needs a qualified clinician (not demonstrated as safe)

1. Grade 2 BP with an already-warm hour gives "walk now, gently and shorter". The reviewer accepted "walk later only if completely fine". Whether a grade 2 reading should ever lead to a same-day walk is a clinical call we have not had reviewed by a physician.
2. Readings without a pulse skip the pulse checks.
3. 12–14 °C for frailer people over 75 (reviewer's suggestion): not built, because age is not stored.
4. Normal BP with an unreported symptom gets green plus "unwell? don't go, press 🆘". This depends on the elder reporting it. The reviewer named this false-reassurance risk.

The video and README present the temperature gain as a **forecast difference in one illustrated morning**, not a health outcome.
