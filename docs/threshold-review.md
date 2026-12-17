# Threshold review: phone-call sheet

> **Done 17 Dec 2026, 13:35 IST** with a 4th-year MBBS student (role only). Answers, quotes and the changes they led to are in [`user-research.md`](user-research.md) and [`rules.md`](rules.md).

**For:** a call with someone who has medical training (a doctor, nurse or medical student).
**Takes:** about 10 minutes. Read each line out, ask the question, and write the answer in the right-hand column.
**Before you start, ask:** "Can I write down what you say and use it in our project? Can I name your role (for example 'MBBS student, 3rd year') but not your name?" If they say no, don't record anything.

> What Dhoop is, in one breath: *"Elders send a photo of their BP machine screen on Telegram every winter morning. Fixed rules, not AI, decide: walk now, wait for the sun, rest and re-measure, or call 112. If something's wrong, or he goes silent, his family gets alerted until someone calls him. It never talks about medicine."*

## 1. BP and pulse levels

| # | Our rule | What Dhoop does | Question to ask | Their answer |
|---|---|---|---|---|
| 1 | Systolic **≥ 180** or diastolic **≥ 110** | 🔴 No walk. Rest 15 min, measure again. Still high, or no new photo in 20 min → family alerted | "Is 180/110 the right line for 'don't walk, re-check, tell family'? Is 15 minutes of rest right before the re-check?" | |
| 2 | Systolic **160–179** or diastolic **100–109** | 🟡 Walk only in the warm part of the day (first hour ≥ 12 °C, before 4 pm) | "Is 'walk later when it's warmer' sensible at this level, or should it be 'no walk today'?" | |
| 3 | Systolic **≥ 25 above his own usual** | 🟡 Same as row 2 | "Is +25 over his own normal a sensible warning, or is it too loose or too tight?" | |
| 4 | Systolic **< 90** | 🔴 Rest and re-check | "Is under 90 the right 'too low' line for someone of 65+?" | |
| 5 | Pulse **< 50** or **> 120** | 🔴 Rest and re-check | "Are 50 and 120 right? Should a pulse of, say, 105 at rest also be flagged?" | |
| 6 | Anything else, and it's **≥ 10 °C** outside | 🟢 Walk now, with a cap and muffler | "Anything missing that should stop a walk?" | |

## 2. Cold

| # | Our rule | Question | Their answer |
|---|---|---|---|
| 7 | Below **10 °C** now → wait; walk in the first hour that reaches **12 °C** | "We chose 10 and 12 °C ourselves; they aren't from a guideline. Do they sound reasonable for an elder with high BP in Bihar? Would you go higher or lower?" | |

## 3. Warning symptoms (🚨 "call 112" and family at once)

Chest pain or pressure · breathlessness · weakness or numbness on one side · slurred speech · sudden severe headache · sudden loss of vision · confusion · fainting · **sudden severe dizziness or loss of balance**

| # | Question | Their answer |
|---|---|---|
| 8 | "Is anything on this list wrong, or missing? Is dizziness on its own enough for 'call 112', or should it be 'sit down, family is told'?" | |

## 4. "Silence is the alarm" timers

| # | Our rule | Question | Their answer |
|---|---|---|---|
| 9 | Says he has a symptom in a voice note, then doesn't answer the "do you have this?" button in **2 min** → family | "Is 2 minutes right?" | |
| 10 | Not back from his walk by **walk length + 20 min** → "are you OK?" → no reply in **10 min** → family | "Too long? Too short?" | |
| 11 | No BP check **45 min** after his usual walk time → "are you OK?" → no reply in **10 min** → family | "Sensible for a daily check-in?" | |
| 12 | Family doesn't confirm a call → reminder every **15 min**, up to 4 times; after that the elder is told to call someone himself or 112 | "Should it give up sooner or later?" | |

## 5. Last two questions

| # | Question | Their answer |
|---|---|---|
| 13 | "What's the most dangerous thing this could get wrong?" | |
| 14 | "Would you be comfortable with your own grandparent using it this week? Why, or why not?" | |

---

**Afterwards:** send me the answers, or a photo of this sheet with notes on it. I'll change any rule they disagree with, with a test for each change. I'll log the call in `docs/user-research.md` as "informal review by <role>, not clinical validation" and note what changed because of it.
