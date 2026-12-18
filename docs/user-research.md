# User research (informal conversations, not a study)

No names without consent. One row per conversation. Quotes come from an Amazon Transcribe transcript of the recorded call, with filler words removed and Transcribe's mishearings corrected in [brackets]; the recording was deleted from S3 afterwards.

| Date (IST) | Who (role, age band, place) | What they said (word for word, with permission) | What we changed |
|---|---|---|---|
| 17 Dec, 13:35 (phone, ~5 min) | 4th-year MBBS student, Mumbai. Asked to be named by role only; agreed on the recording to being quoted | 180/110 rule: "safely conservative". Grade 2: walk later "only if it feels completely fine. Otherwise, you should skip today's [walk] or recheck once". Resting pulse "over 100 is already worth a yellow warning". Stop the walk for "fever, dizziness, feeling unwell, or an irregular heartbeat icon on the BP screen". For 112: "add cold sweats and sudden nausea", but "keep dizziness alone as sit down and alert family unless paired with other red flags". 2 min to confirm a symptom is "slightly tight for an elder… 3 minutes gives them time without losing urgency". 10/12 °C: "practical for [Bihar] winters, don't go lower", consider 12–14 °C for frailer 75+. Family re-alerts: "escalating to a backup family contact after 30 minutes is safer". Biggest risks: "OCR misreading [the] BP number, and false reassurance when someone has symptoms with normal BP". Would they let their own grandparent use it: "yes… as a morning safety buddy, as long as it avoids alert fatigue" | Cold sweat and nausea → 112. Dizziness, fever, irregular-beat icon alone → new R1B_STOP_WALK: sit down, no walk, family told (was 112). Pulse 101–120 → yellow. Yellow cards: "only if you feel completely fine". Green cards: "feel unwell? don't go, press 🆘". Symptom confirm 2 → 3 min. **Not changed:** frailer 12–14 °C (we don't store age); backup contact (every linked relative is already alerted at once). 14 new tests. See `docs/rules.md` [R] |

## Family trial (reported by the team lead, 18 Dec)

The team lead's father and grandfather tried Dhoop, and the team lead reports that both responded very positively. The father's response is a family member's summary, so it isn't quoted.

| Who (role) | What he said, as the team lead sent it to us | Meaning | What we changed |
|---|---|---|---|
| Grandfather of a team member | "अरे बेटा! मुझे वो बो वाला बॉट बहुत पसंद आया! 😄" | "Oh, son! I really liked that [BP] bot!" ("बो" is as received; we read it as "BP") | Nothing yet: we still need to ask what confused him |

He agreed to his words being shown publicly without his name (confirmed by the team lead, 18 Dec). One warm reaction from a relative, passed on by family. It shows he liked it, not that it helped his health.

## Outside test of the live site by an AI (18 Dec)

**This was an AI tester in a phone-sized desktop browser, not a person.** It counts as a bug hunt, not as user evidence. It scored idea 9, ease of use 6 and design 8 out of 10, before the fixes below.

| What it found | What we changed |
|---|---|
| **Chest pain with 132/84: the son's phone said "BP out of range again (132/84)"**, with no chest pain and no 112 | The website now passes the cause to the workflow and shows the alert the server really wrote. The Telegram bot already named the symptom, but its family alert never said 112; now it does |
| "Call 112 now" looked like a button but was text | It is a call link (`tel:112`) |
| The page said "press 🆘", which only the bot has | The page says: tell someone at home |
| "Hear it in Hindi" stopped the voice if tapped while it played | The button changes to "Stop" while it plays |
| The re-check appeared 2.5 screens down with no sign of it | A bar at the bottom of the screen says what is needed and goes there |
| The chest pain box was below the buttons and stayed ticked | It is above them, and clears after each check. Correcting a number keeps it |
| 300/20 typed: "New photo needed" | "Check the numbers" |
| Small text; codes such as `chest_pain` in messages | Larger text; plain words |
| 159/99 is green, without saying it is close to 160/100 | Dhoop now says so, and to walk gently. Each person's limit can also be lowered in the bot, if his doctor says so (`docs/rules.md`) |

It also read a clean generated image correctly (157/93/71) and confirmed that a picture that isn't a BP machine is refused. It could not judge the Hindi voice. **Still needed: real people trying it cold.**

## A doctor on the 160/100 line (18 Dec, passed on by the team lead)

The doctor agreed to be quoted by role only, without a name (confirmed by the team lead). Specialty not recorded. Their words, as the team lead sent them to us:

> "160/100 mmHg is a reasonable default ceiling to delay a cold-morning walk without causing alert fatigue, though a lower cutoff (140/90 to 150/95 mmHg) is safer for high-risk elders with heart disease, diabetes, or stroke history. Keeping 160/100 paired with your +25 mmHg systolic surge check is a solid middle ground—just make the cutoff adjustable per user if a doctor wants it lower."

| What the doctor advised | What we changed |
|---|---|
| 160/100 is a reasonable default for delaying a cold-morning walk without causing alert fatigue | Kept as the default |
| 140/90 to 150/95 is safer for high-risk elders: heart disease, diabetes, an earlier stroke. Make it adjustable per person if their doctor wants it lower | `/limit` in the bot: 150/95 or 140/90, never above 160/100 |
| 160/100 works well together with the "+25 above his own normal" check | Kept as it is |

Informal advice on one threshold, not clinical validation.
