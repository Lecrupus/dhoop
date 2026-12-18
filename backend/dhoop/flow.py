"""Tasks the follow-up state machine calls. Each works for Telegram (real) and web (judge demo).

Silence is the alarm: every "ask" stores a task token and waits for his tap. If he can't
answer (dizzy, fallen, phone out of reach), the state machine times out and alerts family.
"""
from __future__ import annotations

import json

from . import pipeline, voice
from .bot import Deps, stats_group, tell

RECHECK_HI = "⏰ पंद्रह मिनट हो गए। कृपया दोबारा BP नापकर मशीन की स्क्रीन की फ़ोटो भेजिए।"
WALK_SAFETY_HI = ("रास्ते में चक्कर, सीने में दर्द या साँस फूले, तो रुकिए, बैठिए, और नीचे 🆘 दबाइए। "
                  "लौटकर '🏠 लौट आया' दबाइए।")

DEMO_TAG = "\n\n🎬 डेमो टाइमर: समय छोटा किया गया है (असली में मिनट)।"


def _tag(inp: dict) -> str:
    return DEMO_TAG if inp.get("demo_speed") else ""


# What the family is told, by why the alert started.
FAMILY_WHY = {
    "red": "का BP दोबारा भी सीमा से बाहर है ({reading})",
    "no_recheck": "का BP ज़्यादा था ({reading}) और 20 मिनट में दोबारा नापकर नहीं भेजा",
    "emergency": "ने ख़तरे वाली तकलीफ़ बताई है: {symptom}",
    "stop_walk": "ने तकलीफ़ बताई है: {symptom}। उन्हें बैठने और आज वॉक न करने को कहा है",
    "unreachable": "तक मेरा संदेश नहीं पहुँच पा रहा, इसलिए पता नहीं कि वे ठीक हैं या नहीं",
    "unreachable_red": "का BP ज़्यादा था ({reading}), और दोबारा नापने का संदेश उन तक नहीं पहुँच पाया",
    "sos": "ने 🆘 दबाया है: तबीयत ठीक नहीं",
    "symptom_silent": "ने तकलीफ़ बताई (\"{heard}\") और फिर जवाब नहीं दिया",
    "missed_checkin": "ने आज सुबह BP चेक नहीं किया, और \"क्या आप ठीक हैं?\" का जवाब भी नहीं दिया",
    "walk_silent": "{walk_time} बजे वॉक पर गए थे, और अब तक लौटकर नहीं बताया, न जवाब दिया",
}


# A warning symptom: the relative must hear "112" too, not only "phone him".
CALL_HIM = "कृपया उन्हें अभी फ़ोन कीजिए।"
FAMILY_DO = {
    "emergency": "मैंने उन्हें 112 पर कॉल करने को कहा है। उन्हें अभी फ़ोन कीजिए, और 112 पर कॉल न हुआ हो तो आप ख़ुद 112 पर कॉल कीजिए।",
    "sos": CALL_HIM + " सीने में दर्द या साँस फूले, या फ़ोन न उठे, तो 112 पर कॉल कीजिए।",
    "symptom_silent": CALL_HIM + " फ़ोन न उठे तो 112 पर कॉल कीजिए।",
}


def handle(event: dict, deps: Deps) -> dict:
    action = event["action"]
    inp = event.get("input") or {}
    pipeline.log("flow", action=action, kind=event.get("kind"), channel=inp.get("channel"),
                 follow_up=inp.get("follow_up"), level=inp.get("level"),
                 attempts=(inp.get("attempts") or {}).get("n"))
    if action == "ask_recheck":
        return ask_recheck(event["token"], inp, deps)
    if action == "ask":
        return ask(event["kind"], event["token"], inp, deps)
    if action == "alert_family":
        return alert_family(event["token"], inp, deps)
    if action == "notify":
        return notify(event["kind"], inp, deps)
    raise ValueError(f"unknown action {action}")


def ask_recheck(token: str, inp: dict, deps: Deps) -> dict:
    if inp["channel"] == "web":
        deps.store.update_demo(inp["demo_id"], state="waiting_recheck", recheck_token=token)
        return {"ok": True}
    prof = deps.store.get_profile(inp["user"]) or {}
    deps.store.put_token(inp["user"], "RECHECK", token)
    if prof.get("chat_id"):
        deps.tg.send(prof["chat_id"], RECHECK_HI + _tag(inp))
        _say(deps, prof["chat_id"], RECHECK_HI[2:])
    return {"ok": True}


def ask(kind: str, token: str, inp: dict, deps: Deps) -> dict:
    """kind: confirm (symptom heard) | walk (on the walk) | ok (are you OK?)."""
    if inp["channel"] == "web":
        deps.store.update_demo(inp["demo_id"], state=f"waiting_{kind}", **{f"{kind}_token": token})
        return {"ok": True}
    key = inp["user"]
    prof = deps.store.get_profile(key) or {}
    chat = prof.get("chat_id")
    deps.store.put_token(key, kind.upper(), token)
    if not chat or kind == "confirm":      # the confirm question was already sent with the transcript
        return {"ok": True}
    if kind == "walk":
        if inp.get("walk_at"):
            t = inp.get("temp_at_walk_c")
            text = f"☀️ अब धूप है{f', {round(t)} डिग्री' if t is not None else ''}। अब वॉक पर जा सकते हैं, गरम कपड़े पहनकर। "
        else:
            text = "🚶 वॉक पर जाइए, गरम कपड़े पहनकर। "
        text += WALK_SAFETY_HI
        deps.tg.send(chat, text + _tag(inp), buttons=[[("🏠 लौट आया", "back")], [("आज वॉक नहीं", "nowalk")]])
        _say(deps, chat, text.lstrip("☀️🚶 ").replace("🆘", "मदद वाला बटन").replace("'🏠 लौट आया'", "लौट आया"))
    elif kind == "ok":
        why = {"walk_watch": "आपने अभी तक वॉक से लौटकर नहीं बताया।",
               "missed_checkin": "आज सुबह BP चेक नहीं हुआ।"}.get(inp.get("follow_up"), "")
        then = ("नीचे दबाइए, नहीं तो मैं आपके परिवार को बता दूँगी।" if prof.get("family") else
                "नीचे दबाइए। अभी परिवार का कोई जुड़ा नहीं है: /family से किसी को जोड़िए।")
        text = f"🙏 {why} क्या आप ठीक हैं? {then}"
        deps.tg.send(chat, text + _tag(inp), buttons=[[("👍 मैं ठीक हूँ", "ok_fine")], [("🆘 मदद चाहिए", "sos")]])
        _say(deps, chat, text[2:])
    return {"ok": True}


# Alerts that exist only because he went quiet. Any reply from him ends these; red BP,
# SOS and symptom alerts keep repeating until family taps (alert fatigue, 17 Dec review).
SILENCE_ONLY = ("walk_silent", "missed_checkin", "unreachable")


def alert_reason(inp: dict) -> str:
    reason = inp.get("reason") or ("emergency" if inp.get("level") == "emergency" else "red")
    if reason == "red" and "recheck_error" in inp:    # timed out waiting for the re-check photo
        reason = "no_recheck"
    if inp.get("follow_up") == "confirm_symptom":
        reason = "symptom_silent"
    if inp.get("follow_up") in ("walk_watch", "missed_checkin"):
        reason = "walk_silent" if inp["follow_up"] == "walk_watch" else "missed_checkin"
    if "unreachable" in inp:      # we never got the question to him: don't say he ignored it
        reason = "unreachable_red" if inp.get("follow_up") == "recheck_15m" else "unreachable"
    return reason


def family_message(inp: dict, rel: str, n: int) -> str:
    reason = alert_reason(inp)
    latest = (inp.get("recheck") or {}).get("reading") or inp.get("reading")
    why = FAMILY_WHY[reason].format(reading=latest, symptom=inp.get("symptom_hi", ""),
                                    heard=inp.get("heard", ""), walk_time=inp.get("walk_time_hi", ""))
    again = f" (दोबारा याद दिला रही हूँ: {n + 1})" if n else ""
    icon = "🟠" if reason in ("missed_checkin", "walk_silent", "stop_walk", "unreachable") else "🔴"
    return (f"{icon} धूप अलर्ट{again}\n\n{rel} {why}। {FAMILY_DO.get(reason, CALL_HIM)}\n"
            "बात हो जाने के बाद नीचे का बटन दबाइए, तब तक मैं याद दिलाती रहूँगी।" + _tag(inp))


def alert_family(token: str, inp: dict, deps: Deps) -> dict:
    n = (inp.get("attempts") or {}).get("n", 0)
    latest = (inp.get("recheck") or {}).get("reading") or inp.get("reading")
    if inp["channel"] == "web":
        deps.store.update_demo(inp["demo_id"], state="family_alerted", ack_token=token, alerts=n + 1, reading=latest,
                               family_text=family_message(inp, "पापा", n))
        return {"ok": True}
    elder = inp["user"]
    prof = deps.store.get_profile(elder) or {}
    family = prof.get("family") or []
    if not family:
        if prof.get("chat_id"):
            deps.tg.send(prof["chat_id"], "परिवार का कोई सदस्य अभी जुड़ा नहीं है, इसलिए किसी को नहीं बता पाई। "
                                          "कृपया ख़ुद किसी अपने को फ़ोन कीजिए। तकलीफ़ हो तो 112। /family से किसी को जोड़िए।")
        _succeed(deps, token, {"acked": False, "reason": "no_family"})
        return {"ok": True, "family": 0}
    deps.store.put_token(elder, "ESCALATE", token, why=alert_reason(inp))
    sent = _tell_family(elder, family, inp, n, deps)
    if not sent:      # nobody got it: fail the task so Step Functions tries again
        raise RuntimeError("family alert reached no one")
    if prof.get("chat_id") and n == 0:
        if tell(deps, prof["chat_id"], "👨‍👩‍👦 मैंने आपके परिवार को बता दिया है। तब तक बैठकर आराम कीजिए।"):
            _say(deps, prof["chat_id"], "मैंने आपके परिवार को बता दिया है। तब तक बैठकर आराम कीजिए।")
    deps.store.bump({"family_alerts": 1}, sk=stats_group(prof))
    return {"ok": True, "family": sent}


def _tell_family(elder: str, family: list, inp: dict, n: int, deps: Deps) -> int:
    """One relative who blocked the bot must not stop the others from hearing."""
    sent = 0
    for fkey in family:
        fam = deps.store.get_profile(fkey, family=True)
        if not fam:
            continue
        rel = (fam.get("watching") or {}).get(elder, "आपके परिजन")
        sent += tell(deps, fam["chat_id"], family_message(inp, rel, n),
                     buttons=[[("✅ मैंने कॉल कर लिया", f"ack_{elder}")]])
    return sent


MAX_RESCUES = 2


def rescue(inp: dict, event_id: str, status: str, deps: Deps) -> dict:
    """The safety net. EventBridge calls this when a follow-up run dies for any reason the
    workflow could not catch. A dead run looks exactly like "all is well", so it becomes an alert."""
    if inp.get("channel") != "telegram" or not inp.get("user"):
        pipeline.log("rescue", status=status, result="ignored")
        return {"ok": True, "rescued": False}
    n = int(inp.get("rescues") or 0)
    reason = inp.get("reason")
    if not reason:
        reason = ("emergency" if inp.get("level") == "emergency" and inp.get("symptom_hi") else
                  "unreachable_red" if inp.get("follow_up") == "recheck_15m" or inp.get("level") == "red"
                  else "unreachable")
    again = {**inp, "follow_up": "escalate_now", "reason": reason, "rescues": n + 1, "attempts": {"n": 0},
             "ack_timeout_s": inp.get("ack_timeout_s") or 900}
    for k in ("recheck_error", "confirm_silent", "walk_silent", "ok_silent", "unreachable", "ack_error"):
        again.pop(k, None)
    if n < MAX_RESCUES:
        deps.clients["sfn"].start_execution(stateMachineArn=deps.cfg["state_machine_arn"],
                                            name=f"rescue-{event_id}", input=json.dumps(again))
        pipeline.log("rescue", status=status, result="restarted", reason=reason, rescues=n + 1)
        return {"ok": True, "rescued": True}
    prof = deps.store.get_profile(inp["user"]) or {}      # the workflow itself is broken: tell them directly
    sent = _tell_family(inp["user"], prof.get("family") or [], again, 0, deps)
    pipeline.log("rescue", status=status, result="told_directly", reason=reason, family=sent)
    return {"ok": True, "rescued": sent > 0}


def notify(kind: str, inp: dict, deps: Deps) -> dict:
    if inp.get("channel") == "web":
        state = {"settled": "settled", "acked": "acked", "no_answer": "no_answer"}.get(kind, "done")
        deps.store.update_demo(inp["demo_id"], state=state)
        return {"ok": True}
    prof = deps.store.get_profile(inp["user"]) or {}
    chat = prof.get("chat_id")
    if not chat:
        return {"ok": False}
    if kind == "acked" and (inp.get("ack") or {}).get("acked"):
        deps.tg.send(chat, "✅ आपके परिवार ने संदेश देख लिया है और बताया है कि उन्होंने फ़ोन किया। "
                           "फ़ोन न आया हो तो ख़ुद उन्हें फ़ोन कीजिए। आराम से बैठिए। 🙏")
    elif kind == "no_answer":
        deps.tg.send(chat, "परिवार से अभी जवाब नहीं आया। कृपया ख़ुद किसी अपने को फ़ोन कीजिए। "
                           "सीने में दर्द, साँस फूलना या चक्कर हो तो अभी 112 पर कॉल कीजिए।")
    return {"ok": True}


def _succeed(deps: Deps, token: str, output: dict):
    sfn = deps.clients.get("sfn")
    if sfn is not None:
        sfn.send_task_success(taskToken=token, output=json.dumps(output))


def _say(deps: Deps, chat_id, text: str):
    polly = deps.clients.get("polly")
    if polly is None:
        return
    try:
        audio, _ = voice.speak(text, polly)
        deps.tg.send_voice(chat_id, audio)
    except Exception as e:
        pipeline.log("voice_failed", error=type(e).__name__)
