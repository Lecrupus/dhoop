"""Tasks the follow-up state machine calls. Each works for Telegram (real) and web (judge demo)."""
from __future__ import annotations

import json

from . import pipeline, voice
from .bot import Deps

RECHECK_HI = "⏰ पंद्रह मिनट हो गए। कृपया दोबारा BP नापकर मशीन की स्क्रीन की फ़ोटो भेजिए।"


def handle(event: dict, deps: Deps) -> dict:
    action = event["action"]
    inp = event.get("input") or {}
    pipeline.log("flow", action=action, kind=event.get("kind"), channel=inp.get("channel"),
                 level=inp.get("level"), attempts=(inp.get("attempts") or {}).get("n"))
    if action == "ask_recheck":
        return ask_recheck(event["token"], inp, deps)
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
        deps.tg.send(prof["chat_id"], RECHECK_HI)
        _say(deps, prof["chat_id"], RECHECK_HI[2:])
    return {"ok": True}


def alert_family(token: str, inp: dict, deps: Deps) -> dict:
    n = (inp.get("attempts") or {}).get("n", 0)
    latest = (inp.get("recheck") or {}).get("reading") or inp.get("reading")   # the re-check, if there was one
    if inp["channel"] == "web":
        deps.store.update_demo(inp["demo_id"], state="family_alerted", ack_token=token, alerts=n + 1, reading=latest)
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
    deps.store.put_token(elder, "ESCALATE", token)
    again = f" (दोबारा याद दिला रही हूँ: {n + 1})" if n else ""
    sent = 0
    for fkey in family:
        fam = deps.store.get_profile(fkey, family=True)
        if not fam:
            continue
        rel = (fam.get("watching") or {}).get(elder, "आपके परिजन")
        what = ("ने ख़तरे वाली तकलीफ़ बताई है" if inp.get("level") == "emergency"
                else f"का BP दोबारा भी सीमा से बाहर है ({latest})")
        deps.tg.send(fam["chat_id"],
                     f"🔴 धूप अलर्ट{again}\n\n{rel} {what}। कृपया उन्हें अभी फ़ोन कीजिए।\n"
                     "बात हो जाने के बाद नीचे का बटन दबाइए, तब तक मैं याद दिलाती रहूँगी।",
                     buttons=[[("✅ मैंने कॉल कर लिया", f"ack_{elder}")]])
        sent += 1
    if prof.get("chat_id") and n == 0:
        deps.tg.send(prof["chat_id"], "👨‍👩‍👦 मैंने आपके परिवार को बता दिया है। तब तक बैठकर आराम कीजिए।")
    deps.store.bump({"family_alerts": 1})
    return {"ok": True, "family": sent}


def notify(kind: str, inp: dict, deps: Deps) -> dict:
    if inp.get("channel") == "web":
        state = {"settled": "settled", "acked": "acked", "no_answer": "no_answer", "ask_waited": "done"}[kind]
        deps.store.update_demo(inp["demo_id"], state=state)
        return {"ok": True}
    prof = deps.store.get_profile(inp["user"]) or {}
    chat = prof.get("chat_id")
    if not chat:
        return {"ok": False}
    if kind == "acked" and (inp.get("ack") or {}).get("acked"):
        deps.tg.send(chat, "✅ आपके परिवार ने संदेश देख लिया है और फ़ोन किया है। आराम से बैठिए। 🙏")
    elif kind == "no_answer":
        deps.tg.send(chat, "परिवार से अभी जवाब नहीं आया। कृपया ख़ुद किसी अपने को फ़ोन कीजिए। "
                           "सीने में दर्द, साँस फूलना या चक्कर हो तो अभी 112 पर कॉल कीजिए।")
    elif kind == "ask_waited":
        deps.tg.send(chat, "☀️ क्या आज आपने धूप का इंतज़ार करके वॉक की?",
                     buttons=[[("✅ हाँ", "waited_yes"), ("❌ नहीं", "waited_no")]])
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
