# Shot list: feature clips and Dadaji's clip

Every clip is the real bot on the live AWS stack. On a **test profile** (`/test`, then `/demo`), the waits are cut from minutes to seconds, and every message affected says **"🎬 डेमो टाइमर"**. Say the same in the video caption. Dadaji's profile always uses real timers.

## A. Feature clips (team phone or Telegram on the laptop, test profile)

Film the **elder's chat** and, for the alert clips, the **family phone** side by side. A second phone held up to the camera is fine.

| # | Clip | What to do | What should appear | Length |
|---|---|---|---|---|
| A1 | Onboarding | `/delete`, then `/start` → consent → city → walk time → walk length → usual BP. Then `/test` and `/demo` | Hindi questions with big buttons; family link; 🆘 button at the bottom | 25 s |
| A2 | Morning reminder | Claude triggers it from AWS | "🙏 सुप्रभात! बाहर अभी N डिग्री है…" + Kajal voice | 8 s |
| A3 | Photo → decision | Photo of a real BP screen (or type `164 96 78`) | Card with the reading, colour and walk time + Hindi voice note | 12 s |
| A4 | 🔴 re-check | Type `186 104 80` → wait 20 s → type `184 102 80` | "पंद्रह मिनट हो गए…" → family phone: 🔴 alert → tap "✅ मैंने कॉल कर लिया" → elder told "परिवार ने फ़ोन किया" | 30 s |
| A5 | 🆘 one tap | Tap 🆘 तबीयत ठीक नहीं | Spoken "बैठ जाइए…" → family phone buzzes | 10 s |
| A6 | Walk check-in, no reply | Type `124 80 70` → **don't touch** for 60 s → 40 s | Walk message with 🏠 लौट आया → "क्या आप ठीक हैं?" → family: "वॉक पर गए थे और अब तक लौटकर नहीं बताया" | 25 s (cut the waiting) |
| A7 | Missed check-in | Claude triggers the 45-min check from AWS → tap 👍 मैं ठीक हूँ | "आज सुबह BP चेक नहीं हुआ… क्या आप ठीक हैं?" → "धन्यवाद" | 10 s |
| A8 | Dizzy voice note | Hold the mic: "मुझे चक्कर आ रहा है" → don't tap for 30 s | "मैंने सुना: …" with symptom buttons → family alerted | 20 s |
| A9 | Consoles (laptop) | Claude opens them | Step Functions graph of the A4 run (re-check → still high → family), the CloudWatch decisions table, the DynamoDB reading. Recorded as A9a/A9b/A9c with the address bar cropped out. Re-film b/c after the first photo reading | 20 s |

**Honest limits to keep in mind:** the "wait for the sun" 🟡 needs a cold morning, so film it before about 8 AM, or use the judge page's "simulate 6 AM". Walk suggestions stop after 4 PM, so film A6 before 16:00.

## B. Dadaji's clip (real use: the strongest shot in the video)

**Before filming:** ask him on camera, "क्या हम यह वीडियो प्रोजेक्ट में दिखा सकते हैं?" Keep his yes in the raw footage. Showing only his hands and the phone is fine if he'd rather not show his face.

| # | Shot | Notes |
|---|---|---|
| B1 | He wraps the cuff and presses start, in his usual place in the morning | Real reading, whatever it is. Don't ask for a "good" or "bad" number |
| B2 | He taps the camera in Telegram and sends the photo | One take; it's fine if it needs a retake; that's real too |
| B3 | Close-up as the voice reply plays and he listens | Keep the room sound; this is the moment |
| B4 | His reaction in his own words, one question: "यह आपको कैसा लगा?" | Use his exact words with subtitles. Don't script him |
| B5 | Optional: Papa's phone shows the family link joined | Only if Papa has linked |

**Don't:**
- turn on `/test` or `/demo` on his profile
- press 🆘 or act out a symptom on his account (it alerts real family, and it would be staged)
- show his phone number or chat ID on screen

**Afterwards:** note the date, time, reading, the decision and his words in `docs/user-research.md` (role only: "grandfather of a team member, [ADD AGE]"). I'll check that the same reading shows in the logs.
