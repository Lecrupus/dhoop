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
