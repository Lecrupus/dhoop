"""The Telegram conversation: onboarding, the morning check, symptoms, family links.

Everything the elder sees is Hindi and button-first. Typing is never required.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

from . import decide as d
from . import pipeline, reader
from .store import Store, user_key

SOS_TEXT = "🆘 तबीयत ठीक नहीं"
WALK_MINUTES = [30, 45, 60, 90]
WALK_TIMES = ["05:00", "05:30", "06:00", "06:30", "07:00", "07:30", "08:00", "08:30"]
RELATIONS = ["पापा", "दादाजी", "नानाजी", "मम्मी", "दादी", "नानी"]

CONSENT_HI = (
    "🙏 नमस्ते! मैं *धूप* हूँ।\n\n"
    "सर्दी की सुबह, वॉक से पहले आप BP मशीन की स्क्रीन की फ़ोटो भेजिए। "
    "मैं नंबर पढ़कर, आज के मौसम के हिसाब से बोलकर बताऊँगी: अभी जाइए, धूप का इंतज़ार कीजिए, या आज आराम कीजिए। "
    "BP बहुत ज़्यादा हो तो आपके परिवार को भी बताऊँगी।\n\n"
    "मैं क्या रखूँगी: BP के नंबर, समय, आपका शहर (सही पता नहीं), वॉक का समय। आपका नाम नहीं। "
    "फ़ोटो 7 दिन में अपने-आप मिट जाती है। /delete लिखकर सब कुछ कभी भी मिटा सकते हैं।\n\n"
    "⚠️ धूप डॉक्टर नहीं है। दवा के बारे में सिर्फ़ अपने डॉक्टर से पूछिए।\n\n"
    "क्या आप सहमत हैं?")
HELP_HI = ("BP नापिए → स्क्रीन की फ़ोटो भेजिए → मैं बोलकर बताऊँगी।\n"
           "नंबर लिखकर भी भेज सकते हैं: 140 90 72\n"
           "तबीयत ठीक न लगे: नीचे 🆘 दबाइए, या बोलकर वॉइस नोट भेजिए।\n"
           "/limit: डॉक्टर ने आपके लिए BP की सीमा कम रखने को कहा हो तो\n"
           "/family: परिवार के लिए लिंक · /delete: सब मिटाइए · /start: फिर से शुरू")
LEVEL_ICON = {d.GREEN: "🟢", d.YELLOW: "🟡", d.RED: "🔴", d.EMERGENCY: "🚨"}


@dataclass
class Deps:
    tg: Any
    store: Store
    clients: dict
    cfg: dict = field(default_factory=dict)   # salt, bot_username, state_machine_arn, nudge_arn, scheduler_role_arn

    def key(self, chat_id) -> str:
        return user_key(chat_id, self.cfg.get("salt", "dhoop"))


def handle_update(update: dict, deps: Deps) -> str:
    """Returns a short label of what was done (for logs and tests)."""
    if "update_id" in update and not deps.store.first_time_seen(update["update_id"]):
        return "duplicate"
    if "callback_query" in update:
        return _on_button(update["callback_query"], deps)
    msg = update.get("message") or {}
    if not msg:
        return "ignored"
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()

    if text.startswith("/start"):
        arg = text[6:].strip()
        if arg.startswith("fam_"):
            return _family_start(chat_id, arg[4:], deps)
        return _start(chat_id, deps, pilot=arg.startswith("pilot_") and deps.store.use_pilot_code(arg[6:]))
    if text == "/delete":
        return _delete(chat_id, deps)
    if text == "/help":
        deps.tg.send(chat_id, HELP_HI)
        if (deps.store.get_profile(deps.key(chat_id)) or {}).get("step") == "done":
            _send_sos_keyboard(chat_id, deps)       # brings the 🆘 button back if it was hidden
        return "help"

    key = deps.key(chat_id)
    prof = deps.store.get_profile(key)
    if prof and prof.get("step") == "done":
        _elder_is_back(chat_id, key, prof, deps)
    if text in (SOS_TEXT, "/sos") and prof and prof.get("step") == "done":
        return _sos(chat_id, key, prof, deps)
    if text == "/test" and prof:
        if not prof.get("tester"):
            prof["tester"] = True
            deps.store.put_profile(key, prof)
            if prof.get("step") == "done":   # move him out of the real count
                deps.store.bump({"elders_onboarded": -1}, sk="PILOT" if prof.get("pilot") else "VISITOR")
                deps.store.bump({"elders_onboarded": 1}, sk="TEST")
        deps.tg.send(chat_id, "🧪 टेस्ट मोड चालू: आपकी रीडिंग असली बुज़ुर्गों की गिनती में नहीं जुड़ेंगी।")
        return "tester_on"
    if text == "/demo" and prof:
        if not prof.get("tester"):
            deps.tg.send(chat_id, "डेमो टाइमर सिर्फ़ टेस्ट प्रोफ़ाइल के लिए हैं। पहले /test भेजिए।")
            return "demo_needs_test"
        prof["demo_speed"] = not prof.get("demo_speed")
        deps.store.put_profile(key, prof)
        deps.tg.send(chat_id, "🎬 डेमो टाइमर चालू: वॉक और जवाब के समय मिनटों से घटाकर सेकंड कर दिए गए हैं, "
                              "हर संदेश पर लिखा रहेगा। बंद करने के लिए फिर /demo भेजिए।" if prof["demo_speed"]
                     else "डेमो टाइमर बंद: असली समय वापस।")
        return "demo_on" if prof["demo_speed"] else "demo_off"
    if text == "/limit":
        if prof and prof.get("step") == "done":
            return _ask_limit(chat_id, prof, deps)
        deps.tg.send(chat_id, "पहले /start से शुरू कीजिए।")
        return "limit_needs_start"
    if text == "/share" and prof and prof.get("pilot") and prof.get("step") == "done":
        return _ask_share(chat_id, deps)
    if text == "/family":
        if prof and prof.get("step") == "done":
            return _send_family_link(chat_id, key, deps)
        deps.tg.send(chat_id, "पहले /start से शुरू कीजिए।")
        return "family_needs_start"
    if not prof:
        fam = deps.store.get_profile(key, family=True)
        if fam:
            deps.tg.send(chat_id, "आप परिवार के सदस्य के रूप में जुड़े हैं। अलर्ट आने पर यहाँ बताया जाएगा। 🙏")
            return "family_idle"
        return _start(chat_id, deps)

    step = prof.get("step")
    if step == "location":
        if "location" in msg:
            loc = msg["location"]
            return _set_location(chat_id, key, prof, round(loc["latitude"], 1), round(loc["longitude"], 1), None, deps)
        if text:
            from . import weather
            place = weather.geocode(text)
            if not place:
                deps.tg.send(chat_id, "यह जगह नहीं मिली। शहर का नाम फिर लिखिए (जैसे पटना, गया), या 📍 बटन दबाइए।")
                return "geocode_failed"
            return _set_location(chat_id, key, prof, round(place["lat"], 1), round(place["lon"], 1), place["name"], deps)
    if step == "normal" and text:
        typed = reader.parse_typed_reading(text)
        if typed:
            prof["normal_systolic"], prof["normal_diastolic"] = typed[0], typed[1]
        return _finish_onboarding(chat_id, key, prof, deps)
    if step != "done":
        deps.tg.send(chat_id, "पहले ऊपर के सवाल का जवाब दीजिए, या /start लिखिए।")
        return "waiting_onboarding"

    # Morning check: a photo, an image file, or typed numbers.
    photo_id = None
    if msg.get("photo"):
        photo_id = msg["photo"][-1]["file_id"]            # largest size
    elif (msg.get("document") or {}).get("mime_type", "").startswith("image/"):
        photo_id = msg["document"]["file_id"]
    if photo_id:
        return _check(chat_id, key, prof, deps, photo_id=photo_id)
    typed = reader.parse_typed_reading(text) if text else None
    if typed:
        return _check(chat_id, key, prof, deps, typed=typed)
    if msg.get("voice"):
        return _hear(chat_id, key, msg["voice"]["file_id"], deps)
    if text:
        from . import symptoms
        if symptoms.find_symptoms(text):        # typed "mujhe chakkar aa rahe hai"
            return _symptom_check(chat_id, key, text[:200], deps, said="आपने लिखा")
    deps.tg.send(chat_id, HELP_HI)
    return "help"


# -- onboarding ---------------------------------------------------------------

def _start(chat_id, deps: Deps, pilot: bool = False) -> str:
    """pilot: he opened a one-time link the team made for a real, consenting elder. Only those
    people count in the published numbers; anyone else who tries the bot is a visitor."""
    key = deps.key(chat_id)
    prof = deps.store.get_profile(key) or {}
    if pilot:
        joined = prof.get("step") == "done" and not prof.get("pilot")
        prof["pilot"] = True
        if joined:      # already set up: just count him from now on
            deps.store.put_profile(key, prof)
            _bump(deps, prof, {"elders_onboarded": 1})
            tell(deps, chat_id, "✅ आप धूप के पायलट में जुड़ गए। रोज़ की तरह सुबह BP की फ़ोटो भेजिए। 🙏")
            _ask_share(chat_id, deps)
            return "pilot_joined"
    deps.store.put_profile(key, {**prof, "chat_id": chat_id, "step": "consent"})
    deps.tg.send(chat_id, CONSENT_HI, buttons=[[("✅ हाँ, मैं सहमत हूँ", "consent_yes")], [("❌ नहीं", "consent_no")]], md=True)
    return "consent_asked"


def _ask_limit(chat_id, prof, deps: Deps) -> str:
    """The BP from which he waits for warmth. Buttons only, so it can never be mistaken for a reading."""
    now_s, now_d = d.safe_limit(prof.get("high_limit"))
    rows = [[(f"{'✅ ' if (s, di) == (now_s, now_d) else ''}{s}/{di}" + (" (आम सीमा)" if (s, di) == d.LIMITS[0] else ""),
              f"lim_{s}_{di}")] for s, di in d.LIMITS]
    deps.tg.send(chat_id, f"अभी आपकी सीमा {now_s}/{now_d} है। BP इतना या इससे ज़्यादा हो, तो मैं धूप का इंतज़ार करने को कहती हूँ।\n\n"
                          "इसे तभी बदलिए जब आपके डॉक्टर ने कहा हो, जैसे दिल की बीमारी, शुगर या पहले के लकवे में।", buttons=rows)
    return "limit_asked"


def _set_location(chat_id, key, prof, lat, lon, place, deps: Deps) -> str:
    prof.update({"lat": lat, "lon": lon, "place": place, "step": "walk_time"})
    deps.store.put_profile(key, prof)
    rows = [[(t, f"walk_{t}") for t in WALK_TIMES[i:i + 4]] for i in (0, 4)]
    deps.tg.send(chat_id, "📍 जगह मिल गई।", remove_keyboard=True)
    deps.tg.send(chat_id, "आप रोज़ सुबह कितने बजे वॉक पर जाते हैं?", buttons=rows)
    return "walk_time_asked"


def tell(deps: Deps, chat_id, text: str, **kw) -> bool:
    """Send, but never let a Telegram failure stop what comes after it."""
    try:
        deps.tg.send(chat_id, text, **kw)
        return True
    except Exception as e:
        pipeline.log("telegram_failed", what="send", error=type(e).__name__, detail=str(e)[:120])
        return False


def _tell_voice(deps: Deps, chat_id, text: str = "", audio: bytes = b"") -> bool:
    try:
        if not audio:
            from . import voice
            polly = deps.clients.get("polly")
            if polly is None:
                return False
            audio, _ = voice.speak(text, polly)
        deps.tg.send_voice(chat_id, audio)
        return True
    except Exception as e:
        pipeline.log("telegram_failed", what="voice", error=type(e).__name__)
        return False


def _finish_onboarding(chat_id, key, prof, deps: Deps) -> str:
    prof["step"] = "done"
    deps.store.put_profile(key, prof)
    h, m = map(int, prof["walk_time"].split(":"))
    nudge_h, nudge_m = divmod(h * 60 + m - 15, 60)
    deps.tg.send(chat_id, f"✅ तैयार! रोज़ सुबह {nudge_h}:{nudge_m:02d} बजे मैं याद दिलाऊँगी।\n\n"
                          "BP नापिए और मशीन की स्क्रीन की फ़ोटो यहाँ भेजिए। अभी आज़माना हो तो अभी भेजिए।")
    _bump(deps, prof, {"elders_onboarded": 1})
    _send_sos_keyboard(chat_id, deps)
    sent = _send_family_link(chat_id, key, deps)
    if prof.get("pilot"):
        _ask_share(chat_id, deps)
    return sent


def _ask_share(chat_id, deps: Deps) -> str:
    """Nothing about his morning goes on the public page without this yes."""
    tell(deps, chat_id, "एक और सवाल: क्या हम आपकी एक सुबह, बिना नाम के, अपनी वेबसाइट और वीडियो में दिखा सकते हैं?\n\n"
                        "दिखेगा: तारीख़ और समय, BP ज़्यादा था या नहीं (नंबर नहीं), धूप की सलाह, तापमान, और आपने इंतज़ार किया या नहीं।\n"
                        "मना करने पर भी सब कुछ वैसे ही चलेगा। बाद में बदलने के लिए /share लिखिए।",
         buttons=[[("✅ हाँ, दिखा सकते हैं", "share_yes")], [("❌ नहीं", "share_no")]])
    return "share_asked"


def _send_sos_keyboard(chat_id, deps: Deps):
    deps.tg.send(chat_id, "नीचे का 🆘 बटन हमेशा यहीं रहेगा। तबीयत ठीक न लगे तो बस उसे दबाइए: कुछ पढ़ने या लिखने "
                          "की ज़रूरत नहीं, मैं तुरंत आपके परिवार को बता दूँगी।",
                 reply_keyboard=[[{"text": SOS_TEXT}]], persistent=True)


def _send_family_link(chat_id, key, deps: Deps) -> str:
    code = deps.store.new_family_code(key)
    bot = deps.cfg.get("bot_username", "DhoopBot")
    deps.tg.send(chat_id, "👨‍👩‍👦 यह लिंक अपने बेटे, बेटी या किसी अपने को भेजिए। BP बहुत ज़्यादा होने पर "
                          f"मैं उन्हें बताऊँगी:\n\nhttps://t.me/{bot}?start=fam_{code}\n\n(यह लिंक 2 दिन तक चलेगा।)")
    return "family_link_sent"


def _schedule_nudge(key: str, walk_time: str, deps: Deps):
    """Two daily schedules: a nudge 15 min before his walk, and a guard 45 min after it
    that starts the "missed check-in" follow-up if no reading came in today."""
    sch = deps.clients.get("scheduler")
    if sch is None or not deps.cfg.get("nudge_arn"):
        return
    h, m = map(int, walk_time.split(":"))
    for name, offset, kind in (("nudge", -15, "nudge"), ("guard", 45, "guard")):
        th, tm = divmod(h * 60 + m + offset, 60)
        args = dict(Name=f"{name}-{key}", GroupName=deps.cfg.get("schedule_group", "dhoop"),
                    ScheduleExpression=f"cron({tm} {th} * * ? *)", ScheduleExpressionTimezone="Asia/Kolkata",
                    FlexibleTimeWindow={"Mode": "OFF"}, State="ENABLED",
                    Target={"Arn": deps.cfg["nudge_arn"], "RoleArn": deps.cfg["scheduler_role_arn"],
                            "Input": json.dumps({"user": key, "kind": kind})})
        try:
            sch.create_schedule(**args)
        except sch.exceptions.ConflictException:
            sch.update_schedule(**args)


def _delete(chat_id, deps: Deps) -> str:
    key = deps.key(chat_id)
    deps.store.withdraw_first_morning(key)
    n = deps.store.delete_user(key)
    sch = deps.clients.get("scheduler")
    if sch is not None:
        for name in ("nudge", "guard"):      # one missing schedule must not keep the other alive
            try:
                sch.delete_schedule(Name=f"{name}-{key}", GroupName=deps.cfg.get("schedule_group", "dhoop"))
            except Exception as e:
                pipeline.log("schedule_delete_failed", name=name, error=type(e).__name__)
    deps.tg.send(chat_id, f"🗑️ आपका सारा डेटा मिटा दिया गया ({n} चीज़ें)। फिर से शुरू करने के लिए /start लिखिए।")
    return "deleted"


# -- family ---------------------------------------------------------------------

def _family_start(chat_id, code: str, deps: Deps) -> str:
    deps.tg.send(chat_id, "🙏 नमस्ते! आपके परिवार के एक सदस्य ने आपको धूप से जोड़ने का लिंक भेजा है।\n\n"
                          "उनका BP बहुत ज़्यादा या बहुत कम होने पर, या कोई ख़तरे वाली तकलीफ़ होने पर, आपको यहाँ "
                          "संदेश आएगा, और तब तक आता रहेगा जब तक आप \"मैंने कॉल कर लिया\" नहीं दबाते।\n\n"
                          "हम आपका सिर्फ़ Telegram चैट रखेंगे, नाम या नंबर नहीं। वे आपके क्या लगते हैं?",
                 buttons=[[(r, f"rel_{i}_{code}") for i, r in enumerate(RELATIONS[:3])],
                          [(r, f"rel_{i + 3}_{code}") for i, r in enumerate(RELATIONS[3:])]])
    return "family_consent_asked"


def _family_link(chat_id, rel_idx: int, code: str, deps: Deps) -> str:
    elder = deps.store.use_family_code(code)
    if not elder:
        deps.tg.send(chat_id, "यह लिंक पुराना हो गया है। उनसे /family लिखकर नया लिंक मँगवाइए।")
        return "family_code_invalid"
    fkey = deps.key(chat_id)
    fam = deps.store.get_profile(fkey, family=True) or {"chat_id": chat_id, "watching": {}}
    fam["watching"][elder] = RELATIONS[rel_idx]
    deps.store.put_profile(fkey, fam, family=True)
    eprof = deps.store.get_profile(elder) or {}
    eprof.setdefault("family", [])
    if fkey not in eprof["family"]:
        eprof["family"].append(fkey)
    deps.store.put_profile(elder, eprof)
    deps.tg.send(chat_id, f"✅ जुड़ गए। {RELATIONS[rel_idx]} का BP ख़तरे वाला होने पर यहाँ संदेश आएगा।")
    if eprof.get("chat_id"):
        deps.tg.send(eprof["chat_id"], "✅ आपके परिवार का एक सदस्य जुड़ गया है। ज़रूरत पड़ने पर मैं उन्हें बताऊँगी।")
    _bump(deps, eprof, {"family_linked": 1})
    return "family_linked"


# -- the morning check ---------------------------------------------------------

def _check(chat_id, key, prof, deps: Deps, photo_id=None, typed=None, symptoms=()) -> str:
    image = None
    if photo_id:
        image = deps.tg.download_file(photo_id)
        s3 = deps.clients.get("s3")
        if s3 is not None and deps.cfg.get("bucket"):
            s3.put_object(Bucket=deps.cfg["bucket"], Key=f"photos/{key}/{pipeline.now_ist():%Y%m%dT%H%M%S}.jpg",
                          Body=image, ContentType="image/jpeg")
    recheck_token = deps.store.pop_token(key, "RECHECK")
    now = pipeline.now_ist()
    res = pipeline.run_check(image=image, typed=typed, lat=prof["lat"], lon=prof["lon"], now=now,
                             symptoms=symptoms, own_normal=deps.store.own_normal_systolic(key, prof),
                             is_recheck=recheck_token is not None, clients=deps.clients, limit=prof.get("high_limit"))
    if not res["ok"]:
        if recheck_token:   # put it back: we're still waiting for a readable re-check
            deps.store.put_token(key, "RECHECK", recheck_token)
        deps.tg.send(chat_id, "📷 " + res["retake_hi"])
        return "retake:" + str(res.get("problem"))

    dec, rd = res["decision"], res["reading"]
    card = (f"{LEVEL_ICON[dec['level']]} *{dec['title_hi']}*\n\n{dec['card_hi']}\n\n"
            f"पढ़ा गया: {rd['systolic']}/{rd['diastolic']}" + (f", धड़कन {rd['pulse']}" if rd.get("pulse") else "")
            + f"\n_{d.DISCLAIMER_HI}_")
    # Alarm first, talk second: a Telegram failure below must never cancel a follow-up.
    _record(key, prof, now, res, deps)
    walk = False
    if recheck_token:
        _sfn_success(deps, recheck_token, {"level": dec["level"], "reading": f"{rd['systolic']}/{rd['diastolic']}"})
    elif dec["follow_up"] in ("recheck_15m", "escalate_now"):
        _release_pending(key, deps, "new_reading")
        _start_followup(key, dec, rd, now, deps, prof=prof, **alert_cause(dec, res.get("symptoms", [])))
    elif dec["level"] in (d.GREEN, d.YELLOW) and dec["walk_after_hour"] is not None and (
            4 <= now.hour < 12 or prof.get("demo_speed")):
        walk = True
    tell(deps, chat_id, card, buttons=[[("😣 कोई तकलीफ़ है", "sym"), ("✏️ नंबर ग़लत हैं", "fix")]], md=True)
    if res.get("audio"):
        _tell_voice(deps, chat_id, audio=res["audio"])
    if walk:      # after the card, so "walk now" never arrives before the answer
        _release_pending(key, deps, "new_reading")     # one walk watch at a time
        _start_followup(key, {**dec, "follow_up": "walk_watch"}, rd, now, deps, prof=prof)
    return "decision:" + dec["level"]


def _record(key, prof, now: datetime, res: dict, deps: Deps):
    dec, rd = res["decision"], res["reading"]
    iso = now.isoformat(timespec="seconds")
    usual, uh = None, None
    if prof.get("walk_time"):
        uh = int(prof["walk_time"][:2])
        usual = next((f["temp_c"] for f in res["forecast"] if f["hour"] == uh), None)
    # A "real morning" is a pilot elder's reading taken in the morning. A link tried at midnight isn't one.
    morning = 4 <= now.hour < 12
    deps.store.add_reading(key, iso, {
        "usual_hour": uh, "pilot_morning": morning and stats_group(prof) == "PILOT",
        "systolic": rd["systolic"], "diastolic": rd["diastolic"], "pulse": rd.get("pulse"),
        "confidence": rd["confidence"], "read_path": rd["path"], "model_id": rd["model_id"],
        "irregular_beat": rd.get("irregular_beat"),
        "level": dec["level"], "rule": dec["rule"], "temp_now_c": dec["temp_now_c"],
        "walk_after_hour": dec["walk_after_hour"], "temp_at_walk_c": dec["temp_at_walk_c"],
        "temp_at_usual_c": usual})
    counters = {"readings": 1, f"level_{dec['level']}": 1, f"read_{rd['path']}": 1}
    # "Warmer walk" counts only for a real pre-walk check: taken by his usual hour (+1),
    # and the walk was actually moved later. A 10 AM reading proves nothing about 6 AM.
    moved = dec["walk_after_hour"] is not None and dec["walk_after_hour"] > now.hour
    pre_walk = uh is not None and now.hour <= uh + 1
    if dec["level"] == d.YELLOW and moved and pre_walk and dec["temp_at_walk_c"] is not None and usual is not None:
        counters["warmer_walks_n"] = 1
        counters["warmer_walks_sum_c"] = round(dec["temp_at_walk_c"] - usual, 1)
    try:   # one per person per day; also tells the missed-check-in guard that he checked in
        deps.store.t.put_item(Item={"PK": f"USER#{key}", "SK": f"MORNING#{now:%Y-%m-%d}"},
                              ConditionExpression="attribute_not_exists(PK)")
        if morning:
            counters["mornings"] = 1
    except Exception:
        pass
    _bump(deps, prof, counters)
    if prof.get("share_ok") and morning and stats_group(prof) == "PILOT":
        deps.store.offer_first_morning(key)


def stats_group(prof: Optional[dict]) -> str:
    """PILOT: real elders who joined by a team link. TEST: /test profiles. VISITOR: anyone else."""
    prof = prof or {}
    return "TEST" if prof.get("tester") else "PILOT" if prof.get("pilot") else "VISITOR"


def _bump(deps: Deps, prof: Optional[dict], counters: dict):
    deps.store.bump(counters, sk=stats_group(prof))


def alert_cause(dec: dict, symptoms) -> dict:
    """Why the family is being told, when it is a symptom (or the machine's irregular-beat icon)
    and not the BP itself. The website and the bot both use this, so they say the same thing."""
    if not dec["rule"].startswith("R1"):
        return {}
    return {"reason": "emergency" if dec["level"] == d.EMERGENCY else "stop_walk",
            "symptom_hi": ", ".join(d.SYMPTOMS[c] for c in symptoms)}


def followup_payload(user: str, dec: dict, rd: dict, now: datetime, channel: str,
                     demo_id: Optional[str] = None, prof: Optional[dict] = None, **extra) -> dict:
    """Input for the follow-up state machine. Demo runs use seconds, not minutes (labelled in the UI)."""
    demo = channel == "web"
    prof = prof or {}
    walk_at = None
    wh = dec.get("walk_after_hour")
    if wh is not None and wh > now.hour and not demo:
        local = now.replace(hour=wh, minute=0, second=0, microsecond=0)
        walk_at = (local - timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    walk_minutes = int(prof.get("walk_minutes") or 45)
    start_h = wh if (wh is not None and wh > now.hour) else now.hour
    start_m = 0 if (wh is not None and wh > now.hour) else now.minute
    payload = {"user": user, "channel": channel, "follow_up": dec["follow_up"], "level": dec["level"],
            "reading": f"{rd['systolic']}/{rd['diastolic']}",
            "recheck_wait_s": 20 if demo else 900,          # rest before re-measuring
            "recheck_timeout_s": 120 if demo else 1200,     # no new photo in time -> family
            "ack_timeout_s": 60 if demo else 900,           # family silent -> alert again
            "confirm_timeout_s": 180,                       # heard a symptom, no answer -> family (3 min: reviewer)
            "walk_timeout_s": (walk_minutes + 20) * 60,     # not back from the walk -> "are you OK?"
            "ok_timeout_s": 600,                            # no answer to "are you OK?" -> family
            "walk_at": walk_at, "temp_at_walk_c": dec.get("temp_at_walk_c"),
            "demo_speed": bool(prof.get("demo_speed")),
            "walk_time_hi": f"{start_h % 12 or 12}:{start_m:02d}",
            "attempts": {"n": 0}, "demo_id": demo_id, **extra}
    if payload["demo_speed"]:     # test profiles filming the video only; labelled on every message
        payload.update(recheck_wait_s=20, recheck_timeout_s=90, ack_timeout_s=60, confirm_timeout_s=30,
                       walk_timeout_s=60, ok_timeout_s=40, walk_at=None)
    return payload


def _start_followup(key, dec: dict, rd: dict, now: datetime, deps: Deps, prof: Optional[dict] = None, **extra):
    sfn = deps.clients.get("sfn")
    if sfn is None or not deps.cfg.get("state_machine_arn"):
        pipeline.log("followup_not_started", error="no state machine configured", follow_up=dec.get("follow_up"))
        return
    payload = followup_payload(key, dec, rd, now, channel="telegram", prof=prof, **extra)
    sfn.start_execution(stateMachineArn=deps.cfg["state_machine_arn"],
                        name=f"{key[:12]}-{dec['follow_up'][:8]}-{now:%Y%m%dT%H%M%S}", input=json.dumps(payload))


PENDING = ("CONFIRM", "WALK", "OK")


def _release_pending(key, deps: Deps, why: str):
    """End any open 'waiting for him' question, so an old question can't alert family later."""
    for kind in PENDING:
        token = deps.store.pop_token(key, kind)
        if token:
            _sfn_success(deps, token, {"released": why})


def _sfn_success(deps: Deps, token: str, output: dict):
    sfn = deps.clients.get("sfn")
    if sfn is not None:
        try:
            sfn.send_task_success(taskToken=token, output=json.dumps(output))
        except Exception as e:      # the execution may have timed out already
            pipeline.log("task_token_stale", error=type(e).__name__)


def _emergency(chat_id, key, prof, code: str, last: Optional[dict], deps: Deps) -> str:
    """A warning symptom: no BP needed. 112 + family now, or for a stop-walk symptom
    (dizziness, fever, irregular-beat icon) sit down + family now."""
    dec = d.emergency([code]).to_dict()
    pipeline.log("decision", channel="telegram", level=dec["level"], rule=dec["rule"], symptom=code)
    _bump(deps, prof, {f"level_{dec['level']}": 1})
    rd = {"systolic": last["systolic"], "diastolic": last["diastolic"]} if last else {"systolic": "?", "diastolic": "?"}
    _release_pending(key, deps, "emergency")
    _start_followup(key, dec, rd, pipeline.now_ist(), deps, prof=prof, reason="emergency" if dec["level"] == d.EMERGENCY else "stop_walk", symptom_hi=d.SYMPTOMS[code])
    tell(deps, chat_id, f"{LEVEL_ICON[dec['level']]} *{dec['title_hi']}*\n\n{dec['card_hi']}", md=True)
    _tell_voice(deps, chat_id, dec["speech_hi"])
    return f"decision:{dec['level']}"


def _elder_is_back(chat_id, key, prof, deps: Deps) -> bool:
    """He wrote or tapped something. If family is being re-alerted only because he was
    silent (walk not reported, morning check-in missed), end those alerts and tell family
    he has replied. Red BP, SOS and symptom alerts are left alone: they keep repeating
    until a family member taps "I called"."""
    from .flow import SILENCE_ONLY
    item = deps.store.get_token(key, "ESCALATE")
    if not item or item.get("why") not in SILENCE_ONLY:
        return False
    token = deps.store.pop_token(key, "ESCALATE")
    if not token:                       # family tapped at the same moment
        return False
    _sfn_success(deps, token, {"acked": False, "replied": True})
    for fkey in prof.get("family") or []:
        fam = deps.store.get_profile(fkey, family=True)
        if fam:
            rel = (fam.get("watching") or {}).get(key, "आपके परिजन")
            tell(deps, fam["chat_id"], f"✅ {rel} ने अभी बॉट पर जवाब दे दिया है, इसलिए अब मैं दोबारा याद नहीं "
                                         "दिलाऊँगी। फिर भी एक बार फ़ोन करके हाल पूछ लें तो अच्छा।")
    tell(deps, chat_id, "👍 आपके परिवार को बता दिया है कि आपने जवाब दे दिया।")
    _bump(deps, prof, {"silence_alerts_ended_by_reply": 1})
    pipeline.log("silence_alert_ended", why=item.get("why"))
    return True


def _sos(chat_id, key, prof, deps: Deps) -> str:
    """One tap, nothing to read: tell him to sit, and alert family now."""
    text = (("मैं आपके परिवार को अभी बता रही हूँ। " if prof.get("family") else
             "अभी परिवार का कोई जुड़ा नहीं है, इसलिए ख़ुद किसी अपने को फ़ोन कीजिए। ")
            + "बैठ जाइए या लेट जाइए। सीने में दर्द या साँस फूले तो 112 पर कॉल कीजिए।")
    pipeline.log("sos", channel="telegram")
    _bump(deps, prof, {"sos": 1})
    _release_pending(key, deps, "sos")
    last = (deps.store.recent_readings(key, 1) or [None])[0]
    rd = {"systolic": last["systolic"], "diastolic": last["diastolic"]} if last else {"systolic": "?", "diastolic": "?"}
    _start_followup(key, {"follow_up": "escalate_now", "level": "emergency"}, rd, pipeline.now_ist(), deps,
                    prof=prof, reason="sos")
    tell(deps, chat_id, "🆘 " + text)
    _tell_voice(deps, chat_id, text)
    return "sos"


def _hear(chat_id, key, file_id: str, deps: Deps) -> str:
    """Voice note -> Transcribe (hi-IN) -> possible symptoms -> he confirms with a button."""
    from . import symptoms
    tr, s3 = deps.clients.get("transcribe"), deps.clients.get("s3")
    if tr is None or s3 is None or not deps.cfg.get("bucket"):
        deps.tg.send(chat_id, "आवाज़ वाला संदेश अभी नहीं समझ पाती। कोई तकलीफ़ हो तो नीचे बटन दबाइए।",
                     buttons=[[("😣 कोई तकलीफ़ है", "sym")]])
        return "voice_unsupported"
    deps.tg.send(chat_id, "🎧 सुन रही हूँ…")
    text = symptoms.transcribe_voice(deps.tg.download_file(file_id), s3=s3, transcribe=tr,
                                     bucket=deps.cfg["bucket"], key=key)
    pipeline.log("heard", ok=text is not None, chars=len(text or ""))
    if not text:
        deps.tg.send(chat_id, "आवाज़ साफ़ नहीं सुन पाई। कोई तकलीफ़ हो तो नीचे दबाइए।",
                     buttons=[[("😣 कोई तकलीफ़ है", "sym")]])
        return "heard:nothing"
    return _symptom_check(chat_id, key, text, deps, said="मैंने सुना")


def _symptom_check(chat_id, key, text: str, deps: Deps, said: str) -> str:
    """Voice note (transcribed) or typed words -> possible warning signs -> he confirms by button;
    silence for 3 min alerts family."""
    from . import symptoms
    found = symptoms.find_symptoms(text)
    if not found:
        deps.tg.send(chat_id, f"{said}: “{text}”\n\nकोई ख़तरे वाली तकलीफ़ नहीं सुनाई दी। तकलीफ़ हो तो नीचे दबाइए।",
                     buttons=[[("😣 कोई तकलीफ़ है", "sym")]])
        return "heard:none"
    rows = [[(f"हाँ: {d.SYMPTOMS[c]}", f"s_{c}")] for c in found]
    rows.append([("❌ नहीं, ऐसा कुछ नहीं", "s_none")])
    prof = deps.store.get_profile(key) or {}
    demo = "\n\n🎬 डेमो टाइमर: समय छोटा किया गया है (असली में मिनट)।" if prof.get("demo_speed") else ""
    _release_pending(key, deps, "new_voice_note")
    _start_followup(key, {"follow_up": "confirm_symptom", "level": "emergency"}, {"systolic": "?", "diastolic": "?"},
                    pipeline.now_ist(), deps, prof=prof, heard=text[:120])
    tell(deps, chat_id, f"{said}: “{text}”\n\nक्या आपको यह तकलीफ़ है? दबाइए। "
                        "3 मिनट में जवाब नहीं आया तो मैं आपके परिवार को बता दूँगी।" + demo, buttons=rows)
    return "heard:" + ",".join(found)


# -- buttons ------------------------------------------------------------------

def _on_button(cb: dict, deps: Deps) -> str:
    chat_id = cb["message"]["chat"]["id"]
    data = cb.get("data", "")
    try:      # only stops the button's spinner; Telegram refuses old taps, and a 🆘 tap must still count
        deps.tg.answer_callback(cb["id"])
    except Exception as e:
        pipeline.log("telegram_failed", what="answer_callback", error=type(e).__name__)
    key = deps.key(chat_id)

    if data.startswith("rel_"):
        _, idx, code = data.split("_", 2)
        return _family_link(chat_id, int(idx), code, deps)
    if data.startswith("ack_"):
        elder = data[4:]
        token = deps.store.pop_token(elder, "ESCALATE")
        if token:
            _sfn_success(deps, token, {"acked": True})
            _bump(deps, deps.store.get_profile(elder), {"family_acks": 1})
        deps.tg.send(chat_id, "🙏 धन्यवाद। आपने कॉल कर लिया, यह दर्ज हो गया।")
        return "family_acked"

    prof = deps.store.get_profile(key)
    if prof is None:
        return _start(chat_id, deps)
    if prof.get("step") == "done":
        _elder_is_back(chat_id, key, prof, deps)
    if data == "consent_yes":
        prof.update({"step": "location", "consent_at": pipeline.now_ist().isoformat(timespec="seconds")})
        deps.store.put_profile(key, prof)
        deps.tg.send(chat_id, "धन्यवाद 🙏 आप किस शहर में रहते हैं? नीचे 📍 बटन दबाइए, या शहर का नाम लिखिए (जैसे पटना)।",
                     reply_keyboard=[[{"text": "📍 मेरी जगह भेजिए", "request_location": True}]])
        return "location_asked"
    if data == "consent_no":
        deps.store.delete_user(key)
        deps.tg.send(chat_id, "ठीक है, कुछ भी नहीं रखा गया। कभी भी /start लिखकर शुरू कर सकते हैं। 🙏")
        return "consent_declined"
    if data.startswith("walk_"):
        prof.update({"walk_time": data[5:], "step": "walk_len"})
        deps.store.put_profile(key, prof)
        _schedule_nudge(key, prof["walk_time"], deps)
        deps.tg.send(chat_id, "आप कितनी देर वॉक करते हैं? (इतनी देर में लौटकर न बताया तो मैं पूछूँगी कि आप ठीक हैं या नहीं।)",
                     buttons=[[(f"{n} मिनट", f"dur_{n}") for n in WALK_MINUTES]])
        return "walk_len_asked"
    if data.startswith("dur_"):
        prof.update({"walk_minutes": int(data[4:]), "step": "normal"})
        deps.store.put_profile(key, prof)
        deps.tg.send(chat_id, "आपका BP आमतौर पर कितना रहता है? लिखिए, जैसे 130 85\n(पता नहीं तो नीचे दबाइए।)",
                     buttons=[[("पता नहीं", "normal_skip")]])
        return "normal_asked"
    if data == "normal_skip":
        return _finish_onboarding(chat_id, key, prof, deps)
    if data in ("share_yes", "share_no") and prof.get("pilot"):
        prof["share_ok"] = data == "share_yes"
        deps.store.put_profile(key, prof)
        if prof["share_ok"]:
            deps.store.offer_first_morning(key)
        else:
            deps.store.withdraw_first_morning(key)
        tell(deps, chat_id, "🙏 धन्यवाद! आपका नाम और BP के नंबर कभी नहीं दिखेंगे।" if prof["share_ok"]
             else "🙏 ठीक है, आपकी सुबह कहीं नहीं दिखाई जाएगी।")
        return data
    if data.startswith("lim_") and prof.get("step") == "done":
        s, di = d.safe_limit(data[4:].split("_"))
        prof["high_limit"] = [s, di]
        deps.store.put_profile(key, prof)
        pipeline.log("limit_set", limit=f"{s}/{di}")
        deps.tg.send(chat_id, f"✅ आपकी सीमा अब {s}/{di} है। BP इतना या इससे ज़्यादा होने पर मैं धूप का इंतज़ार करने को कहूँगी। "
                              "बदलने के लिए /limit लिखिए।")
        return "limit_set"
    if data == "sym":
        rows = [[(label, f"s_{code}")] for code, label in d.SYMPTOMS.items()]
        rows.append([("✅ कुछ नहीं, बस ठीक नहीं लग रहा", "s_none")])
        deps.tg.send(chat_id, "क्या हो रहा है? दबाइए:", buttons=rows)
        return "symptoms_asked"
    if data == "sos":
        return _sos(chat_id, key, prof, deps)
    if data in ("back", "nowalk"):
        token = deps.store.pop_token(key, "WALK")
        if token:
            _sfn_success(deps, token, {"returned": data == "back"})
        _bump(deps, prof, {"walk_returned" if data == "back" else "walk_skipped": 1})
        last = (deps.store.recent_readings(key, 1) or [{}])[0]
        read_hour = int(last["SK"][len("READING#") + 11:][:2]) if last.get("SK") else None
        postponed = last.get("walk_after_hour") is not None and read_hour is not None and \
            int(last["walk_after_hour"]) > read_hour
        if data == "back" and last.get("level") == d.YELLOW and postponed:
            deps.tg.send(chat_id, "🙏 बढ़िया! क्या आप धूप निकलने के बाद गए थे?",
                         buttons=[[("✅ हाँ", "waited_yes"), ("❌ नहीं", "waited_no")]])
        else:
            deps.tg.send(chat_id, "🙏 ठीक है, दर्ज कर लिया।")
        return data
    if data == "ok_fine":
        token = deps.store.pop_token(key, "OK")
        if token:
            _sfn_success(deps, token, {"fine": True})
        deps.tg.send(chat_id, "🙏 धन्यवाद! ध्यान रखिए।")
        return "ok_fine"
    if data.startswith("s_"):
        code = data[2:]
        token = deps.store.pop_token(key, "CONFIRM")
        if token:
            _sfn_success(deps, token, {"confirmed": code != "none"})
        last = (deps.store.recent_readings(key, 1) or [None])[0]
        if code == "none":
            deps.tg.send(chat_id, "आज वॉक पर मत जाइए, आराम कीजिए। तकलीफ़ बढ़े तो 112 पर कॉल कीजिए। "
                                  "15 मिनट बाद दोबारा BP नापकर फ़ोटो भेज सकते हैं।")
            return "symptom_none"
        return _emergency(chat_id, key, prof, code, last, deps)
    if data == "fix":
        deps.tg.send(chat_id, "ठीक है। मशीन पर जो नंबर हैं, लिखकर भेजिए, जैसे: 140 90 72")
        return "fix_asked"
    if data in ("waited_yes", "waited_no"):
        _bump(deps, prof, {data: 1})
        last = (deps.store.recent_readings(key, 1) or [{}])[0]
        if last.get("SK", "").startswith(f"READING#{pipeline.now_ist():%Y-%m-%d}"):
            deps.store.set_waited(key, last["SK"], data == "waited_yes")
        deps.tg.send(chat_id, "🙏 धन्यवाद, दर्ज कर लिया।" if data == "waited_yes"
                     else "ठीक है। कल धूप का इंतज़ार करके देखिए। 🙏")
        return data
    return "unknown_button"
