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
        return _start(chat_id, deps)
    if text == "/delete":
        return _delete(chat_id, deps)
    if text == "/help":
        deps.tg.send(chat_id, HELP_HI)
        return "help"

    key = deps.key(chat_id)
    prof = deps.store.get_profile(key)
    if text == "/test" and prof:
        if not prof.get("tester"):
            prof["tester"] = True
            deps.store.put_profile(key, prof)
            if prof.get("step") == "done":   # move him out of the real count
                deps.store.bump({"elders_onboarded": -1})
                deps.store.bump({"elders_onboarded": 1}, sk="TEST")
        deps.tg.send(chat_id, "🧪 टेस्ट मोड चालू: आपकी रीडिंग असली बुज़ुर्गों की गिनती में नहीं जुड़ेंगी।")
        return "tester_on"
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
    deps.tg.send(chat_id, HELP_HI)
    return "help"


# -- onboarding ---------------------------------------------------------------

def _start(chat_id, deps: Deps) -> str:
    key = deps.key(chat_id)
    prof = deps.store.get_profile(key) or {}
    deps.store.put_profile(key, {**prof, "chat_id": chat_id, "step": "consent"})
    deps.tg.send(chat_id, CONSENT_HI, buttons=[[("✅ हाँ, मैं सहमत हूँ", "consent_yes")], [("❌ नहीं", "consent_no")]], md=True)
    return "consent_asked"


def _set_location(chat_id, key, prof, lat, lon, place, deps: Deps) -> str:
    prof.update({"lat": lat, "lon": lon, "place": place, "step": "walk_time"})
    deps.store.put_profile(key, prof)
    rows = [[(t, f"walk_{t}") for t in WALK_TIMES[i:i + 4]] for i in (0, 4)]
    deps.tg.send(chat_id, "📍 जगह मिल गई।", remove_keyboard=True)
    deps.tg.send(chat_id, "आप रोज़ सुबह कितने बजे वॉक पर जाते हैं?", buttons=rows)
    return "walk_time_asked"


def _finish_onboarding(chat_id, key, prof, deps: Deps) -> str:
    prof["step"] = "done"
    deps.store.put_profile(key, prof)
    h, m = map(int, prof["walk_time"].split(":"))
    nudge_h, nudge_m = divmod(h * 60 + m - 15, 60)
    deps.tg.send(chat_id, f"✅ तैयार! रोज़ सुबह {nudge_h}:{nudge_m:02d} बजे मैं याद दिलाऊँगी।\n\n"
                          "BP नापिए और मशीन की स्क्रीन की फ़ोटो यहाँ भेजिए। अभी आज़माना हो तो अभी भेजिए।")
    _bump(deps, prof, {"elders_onboarded": 1})
    return _send_family_link(chat_id, key, deps)


def _send_family_link(chat_id, key, deps: Deps) -> str:
    code = deps.store.new_family_code(key)
    bot = deps.cfg.get("bot_username", "DhoopBot")
    deps.tg.send(chat_id, "👨‍👩‍👦 यह लिंक अपने बेटे, बेटी या किसी अपने को भेजिए। BP बहुत ज़्यादा होने पर "
                          f"मैं उन्हें बताऊँगी:\n\nhttps://t.me/{bot}?start=fam_{code}\n\n(यह लिंक 2 दिन तक चलेगा।)")
    return "family_link_sent"


def _schedule_nudge(key: str, walk_time: str, deps: Deps):
    sch = deps.clients.get("scheduler")
    if sch is None or not deps.cfg.get("nudge_arn"):
        return
    h, m = map(int, walk_time.split(":"))
    nh, nm = divmod(h * 60 + m - 15, 60)
    args = dict(Name=f"nudge-{key}", GroupName=deps.cfg.get("schedule_group", "dhoop"),
                ScheduleExpression=f"cron({nm} {nh} * * ? *)", ScheduleExpressionTimezone="Asia/Kolkata",
                FlexibleTimeWindow={"Mode": "OFF"}, State="ENABLED",
                Target={"Arn": deps.cfg["nudge_arn"], "RoleArn": deps.cfg["scheduler_role_arn"],
                        "Input": json.dumps({"user": key})})
    try:
        sch.create_schedule(**args)
    except sch.exceptions.ConflictException:
        sch.update_schedule(**args)


def _delete(chat_id, deps: Deps) -> str:
    key = deps.key(chat_id)
    n = deps.store.delete_user(key)
    sch = deps.clients.get("scheduler")
    if sch is not None:
        try:
            sch.delete_schedule(Name=f"nudge-{key}", GroupName=deps.cfg.get("schedule_group", "dhoop"))
        except Exception:
            pass
    deps.tg.send(chat_id, f"🗑️ आपका सारा डेटा मिटा दिया गया ({n} चीज़ें)। फिर से शुरू करने के लिए /start लिखिए।")
    return "deleted"


# -- family ---------------------------------------------------------------------

def _family_start(chat_id, code: str, deps: Deps) -> str:
    deps.tg.send(chat_id, "🙏 नमस्ते! आपके परिवार के एक सदस्य ने आपको *धूप* से जोड़ने का लिंक भेजा है।\n\n"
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
    deps.store.bump({"family_linked": 1})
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
                             is_recheck=recheck_token is not None, clients=deps.clients)
    if not res["ok"]:
        if recheck_token:   # put it back: we're still waiting for a readable re-check
            deps.store.put_token(key, "RECHECK", recheck_token)
        deps.tg.send(chat_id, "📷 " + res["retake_hi"])
        return "retake:" + str(res.get("problem"))

    dec, rd = res["decision"], res["reading"]
    card = (f"{LEVEL_ICON[dec['level']]} *{dec['title_hi']}*\n\n{dec['card_hi']}\n\n"
            f"पढ़ा गया: {rd['systolic']}/{rd['diastolic']}" + (f", धड़कन {rd['pulse']}" if rd.get("pulse") else "")
            + f"\n_{d.DISCLAIMER_HI}_")
    deps.tg.send(chat_id, card, buttons=[[("😣 कोई तकलीफ़ है", "sym"), ("✏️ नंबर ग़लत हैं", "fix")]], md=True)
    if res.get("audio"):
        deps.tg.send_voice(chat_id, res["audio"])

    _record(key, prof, now, res, deps)

    if recheck_token:
        _sfn_success(deps, recheck_token, {"level": dec["level"], "reading": f"{rd['systolic']}/{rd['diastolic']}"})
    elif dec["follow_up"] in ("recheck_15m", "escalate_now", "ask_waited"):
        _start_followup(key, dec, rd, now, deps)
    return "decision:" + dec["level"]


def _record(key, prof, now: datetime, res: dict, deps: Deps):
    dec, rd = res["decision"], res["reading"]
    iso = now.isoformat(timespec="seconds")
    usual, uh = None, None
    if prof.get("walk_time"):
        uh = int(prof["walk_time"][:2])
        usual = next((f["temp_c"] for f in res["forecast"] if f["hour"] == uh), None)
    deps.store.add_reading(key, iso, {
        "systolic": rd["systolic"], "diastolic": rd["diastolic"], "pulse": rd.get("pulse"),
        "confidence": rd["confidence"], "read_path": rd["path"], "model_id": rd["model_id"],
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
    try:   # one "morning" per person per day
        deps.store.t.put_item(Item={"PK": f"USER#{key}", "SK": f"MORNING#{now:%Y-%m-%d}"},
                              ConditionExpression="attribute_not_exists(PK)")
        counters["mornings"] = 1
    except Exception:
        pass
    _bump(deps, prof, counters)


def _bump(deps: Deps, prof: Optional[dict], counters: dict):
    """Real elders count in STATS/REAL; team testers (/test) count separately in STATS/TEST."""
    deps.store.bump(counters, sk="TEST" if (prof or {}).get("tester") else "REAL")


def followup_payload(user: str, dec: dict, rd: dict, now: datetime, channel: str,
                     demo_id: Optional[str] = None) -> dict:
    """Input for the follow-up state machine. Demo runs use seconds, not minutes (labelled in the UI)."""
    demo = channel == "web"
    walk_at = None
    if dec.get("walk_after_hour") is not None and not demo:
        local = now.replace(hour=dec["walk_after_hour"], minute=5, second=0, microsecond=0)
        walk_at = (local - timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"user": user, "channel": channel, "follow_up": dec["follow_up"], "level": dec["level"],
            "reading": f"{rd['systolic']}/{rd['diastolic']}",
            "recheck_wait_s": 20 if demo else 900,       # rest before re-measuring
            "recheck_timeout_s": 120 if demo else 1200,  # no new photo in time -> family
            "ack_timeout_s": 60 if demo else 900,        # family silent -> alert again
            "walk_at": walk_at, "attempts": {"n": 0}, "demo_id": demo_id}


def _start_followup(key, dec: dict, rd: dict, now: datetime, deps: Deps):
    sfn = deps.clients.get("sfn")
    if sfn is None or not deps.cfg.get("state_machine_arn"):
        return
    payload = followup_payload(key, dec, rd, now, channel="telegram")
    sfn.start_execution(stateMachineArn=deps.cfg["state_machine_arn"],
                        name=f"{key[:12]}-{now:%Y%m%dT%H%M%S}", input=json.dumps(payload))


def _sfn_success(deps: Deps, token: str, output: dict):
    sfn = deps.clients.get("sfn")
    if sfn is not None:
        try:
            sfn.send_task_success(taskToken=token, output=json.dumps(output))
        except Exception as e:      # the execution may have timed out already
            pipeline.log("task_token_stale", error=type(e).__name__)


def _emergency(chat_id, key, prof, code: str, last: Optional[dict], deps: Deps) -> str:
    """A warning symptom: no BP needed. Tell him to call 112 and alert family now."""
    dec = d.emergency([code]).to_dict()
    deps.tg.send(chat_id, f"🚨 *{dec['title_hi']}*\n\n{dec['card_hi']}", md=True)
    polly = deps.clients.get("polly")
    if polly is not None:
        from . import voice
        try:
            audio, _ = voice.speak(dec["speech_hi"], polly)
            deps.tg.send_voice(chat_id, audio)
        except Exception:
            pass
    pipeline.log("decision", channel="telegram", level=dec["level"], rule=dec["rule"], symptom=code)
    _bump(deps, prof, {"level_emergency": 1})
    rd = {"systolic": last["systolic"], "diastolic": last["diastolic"]} if last else {"systolic": "?", "diastolic": "?"}
    _start_followup(key, dec, rd, pipeline.now_ist(), deps)
    return "decision:emergency"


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
    found = symptoms.find_symptoms(text)
    if not found:
        deps.tg.send(chat_id, f"मैंने सुना: “{text}”\n\nकोई ख़तरे वाली तकलीफ़ नहीं सुनाई दी। तकलीफ़ हो तो नीचे दबाइए।",
                     buttons=[[("😣 कोई तकलीफ़ है", "sym")]])
        return "heard:none"
    rows = [[(f"हाँ: {d.SYMPTOMS[c]}", f"s_{c}")] for c in found]
    rows.append([("❌ नहीं, ऐसा कुछ नहीं", "s_none")])
    deps.tg.send(chat_id, f"मैंने सुना: “{text}”\n\nक्या आपको यह तकलीफ़ है? दबाइए:", buttons=rows)
    return "heard:" + ",".join(found)


# -- buttons ------------------------------------------------------------------

def _on_button(cb: dict, deps: Deps) -> str:
    chat_id = cb["message"]["chat"]["id"]
    data = cb.get("data", "")
    deps.tg.answer_callback(cb["id"])
    key = deps.key(chat_id)

    if data.startswith("rel_"):
        _, idx, code = data.split("_", 2)
        return _family_link(chat_id, int(idx), code, deps)
    if data.startswith("ack_"):
        elder = data[4:]
        token = deps.store.pop_token(elder, "ESCALATE")
        if token:
            _sfn_success(deps, token, {"acked": True})
            deps.store.bump({"family_acks": 1})
        deps.tg.send(chat_id, "🙏 धन्यवाद। आपने कॉल कर लिया, यह दर्ज हो गया।")
        return "family_acked"

    prof = deps.store.get_profile(key)
    if prof is None:
        return _start(chat_id, deps)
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
        prof.update({"walk_time": data[5:], "step": "normal"})
        deps.store.put_profile(key, prof)
        _schedule_nudge(key, prof["walk_time"], deps)
        deps.tg.send(chat_id, "आपका BP आमतौर पर कितना रहता है? लिखिए, जैसे 130 85\n(पता नहीं तो नीचे दबाइए।)",
                     buttons=[[("पता नहीं", "normal_skip")]])
        return "normal_asked"
    if data == "normal_skip":
        return _finish_onboarding(chat_id, key, prof, deps)
    if data == "sym":
        rows = [[(label, f"s_{code}")] for code, label in d.SYMPTOMS.items()]
        rows.append([("✅ कुछ नहीं, बस ठीक नहीं लग रहा", "s_none")])
        deps.tg.send(chat_id, "क्या हो रहा है? दबाइए:", buttons=rows)
        return "symptoms_asked"
    if data.startswith("s_"):
        code = data[2:]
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
        deps.tg.send(chat_id, "🙏 धन्यवाद, दर्ज कर लिया।" if data == "waited_yes"
                     else "ठीक है। कल धूप का इंतज़ार करके देखिए। 🙏")
        return data
    return "unknown_button"
