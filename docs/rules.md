# Dhoop's rules ("Dhoop ka niyam")

AI reads the machine. **These rules decide.** They live in [`backend/dhoop/decide.py`](../backend/dhoop/decide.py), run in this order, and each decision logs the rule ID and every rule checked. Unit tests cover them ([`tests/unit/test_decide.py`](../tests/unit/test_decide.py)).

| ID | Condition | What Dhoop says | Why this threshold |
|---|---|---|---|
| R1_SYMPTOMS | Any warning symptom: chest pain or pressure, breathlessness, one-sided weakness or numbness, slurred speech, sudden severe headache, sudden vision loss, confusion, fainting, **sudden cold sweat, sudden nausea or vomiting** | 🚨 "Abhi 112 call kijiye." Family alerted at once | These are emergency signs; no reading is needed to act on them. Cold sweat and nausea added after the 17 Dec review [R] |
| R1B_STOP_WALK | Dizziness or loss of balance, fever, or the machine's irregular-heartbeat icon (reported by him, or seen on the photo by Bedrock; "not sure" counts as not seen), **with no R1 symptom** | 🔴 "Baith jaiye, aaj walk nahi." Family alerted at once. 112 if chest pain, breathlessness, cold sweat or vomiting come with it | Reviewer: keep dizziness alone as "sit down and alert family" unless paired with other red flags [R]. Until 17 Dec dizziness was 112 |
| R2_SEVERE_HIGH | Systolic ≥ 180 or diastolic ≥ 110 | 🔴 No walk. Rest 15 min, re-measure. Still out of range, or no photo in 20 min → family | ISH 2020 treats ≥ 180/110 as the level where a single reading can matter [1] |
| R3_LOW_OR_PULSE | Systolic < 90, or pulse < 50 or > 120 | 🔴 Same as R2 | Team's starting values, not from a guideline. Reviewer called < 90 "the right red line for 65+" and 50/120 "good cutoffs" [R] |
| R4_HIGH_OR_ABOVE_NORMAL | Systolic 160–179 or diastolic 100–109 (ISH grade 2 [1]), **or** at or above a lower limit his doctor asked for, **or** systolic ≥ 25 above his own normal, **or** resting pulse 101–120 | 🟡 Walk only in the first hour ≥ 12 °C before 4 pm, and only if he feels completely fine, otherwise skip today; none → indoor walking only | Grade 2 band from ISH 2020 [1]. Reviewer: walk later "only if it feels completely fine"; +25 is "a sensible warning"; a resting pulse over 100 is "worth a yellow warning" [R]. "Own normal" is the median of his last 7 non-red readings (needs 3), else the number he gave at sign-up |
| R5_COLD_NOW | BP below those bands, but < 10 °C now | 🟡 "Dhoop aane dijiye": walk after the first hour ≥ 12 °C | Team's starting values; see below |
| Time of day | Before 05:00 or from 16:00 | No walk is suggested now: at night it names the first warm morning hour, in the evening (R6_TOO_LATE) it says walk indoors and check again tomorrow | A time-of-day bound, not a medical threshold |
| R6_WALK_NOW | Otherwise | 🟢 Walk now, in a cap, muffler and warm clothes. "Feel unwell? Don't go, press 🆘" (the website says: tell someone at home). Close to his limit, it also says so: walk gently (see below) | Reviewer named false reassurance (symptoms with a normal BP) as a top risk [R] |

**Always:**
- Impossible numbers (systolic not above diastolic, or outside 60–260 / 30–160 / pulse 30–200) are rejected, and he's asked for a new photo, or to retype them if he typed them. Nothing is guessed.
- When the family is alerted about an emergency sign, the message names the sign and tells them to make sure 112 is called.
- No forecast, or a stale one → Dhoop does not give a walk time.
- Dhoop never mentions medicine (a test checks every message) and never says "you're fine". Every card ends "धूप डॉक्टर नहीं है।"

## Why the cold matters (cited)

- **Same 978 adults measured in all four seasons, Ludhiana, Punjab:** systolic BP averaged 9.01 mmHg higher in winter than in summer (95% CI 7.74–10.28); hypertension prevalence was 23.72% in winter vs 10.12% in summer. One city, unadjusted means. Goyal A et al. [2].
- **India, deaths on mornings as cold as ours:** 47,800 (16,800–70,600) medical deaths in 2015 were attributable to temperatures of 0.4–13.8 °C, and 29,600 (20,400–36,900) of them were at age 70 or over. Fu SH et al., Table 2 [3]. *Correction, 18 Dec:* we first quoted the paper's 197,000 figure, but that is for 13.8 °C and warmer, so it did not describe a 10–13 °C Patna morning. The same paper finds that far more deaths are linked to moderate cold, because there are far more such days.
- **What this does not show:** the paper counts daily temperature and deaths, not walks. Nobody has measured whether walking two hours later prevents anything, and Dhoop does not claim it.
- **Older adults, outdoor temperature on the day (France, 8,801 people aged 65+):** systolic BP was 8.0 mmHg lower in the warmest fifth of days (≥ 21.2 °C) than in the coldest (< 7.9 °C), and changes were larger in people over 80 [4]. Checked against the abstract, 18 Dec.

## Who 160/100 is for, and a lower limit for some

160/100 stays the default line between "walk now" and "wait for warmth". For someone with heart disease, diabetes or an earlier stroke, a lower line can be safer, so **each person's limit can be lowered to 150/95 or 140/90** with `/limit` in the Telegram bot, if his doctor has said so. It can never be set above 160/100, and the 180/110 rule and the "+25 above his own normal" rule don't change. Dhoop doesn't ask about illnesses or pick a limit itself.

Within 10 systolic or 5 diastolic of his limit, a green answer also says so, and to walk gently. That margin is the team's own choice.

*Where this came from:* an outside test on 18 Dec questioned a green answer at 159/99. The team lead then asked a doctor, who, as passed on to us, called 160/100 a reasonable default that avoids alert fatigue, especially next to the +25 check, and said a lower line (140/90 to 150/95) is safer for high-risk elders, so it should be adjustable. One informal opinion on this one threshold, not clinical validation of Dhoop.

## About the 10 °C / 12 °C thresholds

These are **cautious starting values chosen by the team**, not guideline numbers; no guideline gives a walking temperature. The 17 Dec reviewer called them "practical for [Bihar] winters, don't go lower", and suggested 12–14 °C for frailer elders over 75 [R]. **Not built:** Dhoop does not store age, so the frailer threshold is not applied. The evidence above links colder air with higher BP and more cardiovascular deaths in India. The rule therefore moves a walk to warmer hours rather than cancelling it. They are constants at the top of `decide.py`, and the app shows them.

## Sources

1. Unger T et al. 2020 International Society of Hypertension Global Hypertension Practice Guidelines. *Hypertension* 2020;75(6):1334–1357. https://pubmed.ncbi.nlm.nih.gov/32370572/ (summary: https://www.aafp.org/pubs/afp/issues/2021/0615/p763.html)
2. Goyal A et al. Factors affecting seasonal changes in blood pressure in North India: a population based four-seasons study. *Indian Heart J* 2018;70(3):360–367. https://pmc.ncbi.nlm.nih.gov/articles/PMC6034019
3. Fu SH, Gasparrini A, Rodriguez PS, Jha P. Mortality attributable to hot and cold ambient temperatures in India: a nationally representative case-crossover study. *PLOS Medicine* 2018. https://pmc.ncbi.nlm.nih.gov/articles/PMC6057641
[R] Informal phone review, 17 Dec 2026, by a 4th-year MBBS student (role only, with consent). Not clinical validation. Notes in [`user-research.md`](user-research.md).

4. Alperovitch A et al. Relationship between blood pressure and outdoor temperature in a large sample of elderly individuals: the Three-City study. *Arch Intern Med* 2009;169(1):75–80. https://pubmed.ncbi.nlm.nih.gov/19139327/
