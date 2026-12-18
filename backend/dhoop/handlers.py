"""Lambda entry points: Telegram webhook, Step Functions tasks, morning nudge, judge web page + API."""
from __future__ import annotations

import base64
import hmac
import json
import mimetypes
import os
import secrets
from functools import lru_cache
from pathlib import Path

import boto3
from botocore.config import Config

from . import bot, flow, pipeline, voice
from .decide import UNWELL_HI, UNWELL_WEB_HI
from .store import Store
from .tg import Telegram

REGION = os.environ.get("AWS_REGION", "ap-southeast-2")
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
CITIES = {"patna": (25.6, 85.1, "पटना"), "gaya": (24.8, 85.0, "गया"), "muzaffarpur": (26.1, 85.4, "मुज़फ़्फ़रपुर"),
          "bhagalpur": (25.2, 87.0, "भागलपुर"), "delhi": (28.6, 77.2, "दिल्ली"), "lucknow": (26.8, 80.9, "लखनऊ")}


@lru_cache(maxsize=1)
def _clients() -> dict:
    cfg = Config(retries={"max_attempts": 2, "mode": "standard"}, connect_timeout=3, read_timeout=20)
    return {name: boto3.client(svc, region_name=REGION, config=cfg) for name, svc in (
        ("bedrock", "bedrock-runtime"), ("rekognition", "rekognition"), ("polly", "polly"), ("s3", "s3"),
        ("sfn", "stepfunctions"), ("scheduler", "scheduler"), ("ssm", "ssm"), ("transcribe", "transcribe"))}


@lru_cache(maxsize=4)
def _secret(name: str) -> str:
    return _clients()["ssm"].get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def _deps(need_telegram: bool = True) -> bot.Deps:
    c = _clients()
    tg = Telegram(_secret(os.environ["TOKEN_PARAM"])) if need_telegram else None
    table = boto3.resource("dynamodb", region_name=REGION).Table(os.environ["TABLE"])
    return bot.Deps(tg=tg, store=Store(table), clients=c, cfg={
        "salt": _secret(os.environ["SECRET_PARAM"]), "bot_username": os.environ.get("BOT_USERNAME", ""),
        "state_machine_arn": os.environ.get("STATE_MACHINE_ARN"), "nudge_arn": os.environ.get("NUDGE_ARN"),
        "scheduler_role_arn": os.environ.get("SCHEDULER_ROLE_ARN"), "schedule_group": os.environ.get("SCHEDULE_GROUP"),
        "bucket": os.environ.get("BUCKET")})


# -- Telegram webhook ---------------------------------------------------------

def webhook(event, _ctx):
    got = (event.get("headers") or {}).get("x-telegram-bot-api-secret-token", "")
    if not hmac.compare_digest(got, _secret(os.environ["SECRET_PARAM"])):
        return {"statusCode": 403, "body": "forbidden"}
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    try:
        result = bot.handle_update(json.loads(body), _deps())
        pipeline.log("update", result=result)
    except Exception as e:   # never make Telegram retry a poison update forever
        pipeline.log("update_error", error=type(e).__name__, detail=str(e)[:300])
    return {"statusCode": 200, "body": "ok"}


# -- Step Functions tasks -----------------------------------------------------

def flow_task(event, _ctx):
    channel = (event.get("input") or {}).get("channel")
    return flow.handle(event, _deps(need_telegram=channel != "web"))


# -- EventBridge rule: a follow-up run died --------------------------------------

def rescue(event, _ctx):
    det = event.get("detail") or {}
    return flow.rescue(json.loads(det.get("input") or "{}"), event["id"], det.get("status", "?"), _deps())


# -- EventBridge Scheduler: 15 minutes before his walk --------------------------

def nudge(event, _ctx):
    deps = _deps()
    prof = deps.store.get_profile(event["user"])
    if not prof or prof.get("step") != "done":
        return {"ok": False}
    if event.get("kind") == "guard":
        # force: only for filming a test profile (NudgeFn has no public trigger; we invoke it by hand)
        return _guard(event["user"], prof, deps, force=bool(event.get("force")) and bool(prof.get("tester")))
    forecast = pipeline.weather.fetch_today(prof["lat"], prof["lon"], pipeline.now_ist())
    now_t = next((h.temp_c for h in forecast or [] if h.hour == pipeline.now_ist().hour), None)
    temp = f" बाहर अभी {round(now_t)} डिग्री है।" if now_t is not None else ""
    text = f"🙏 सुप्रभात!{temp} वॉक से पहले BP नाप लीजिए, और मशीन की स्क्रीन की फ़ोटो यहाँ भेजिए।"
    if not prof.get("family"):
        text += " और /family से किसी अपने को जोड़िए, ताकि ज़रूरत पर मैं उन्हें बता सकूँ।"
    deps.tg.send(prof["chat_id"], text)
    try:
        audio, _ = voice.speak(text[2:], deps.clients["polly"])
        deps.tg.send_voice(prof["chat_id"], audio)
    except Exception:
        pass
    bot._bump(deps, prof, {"nudges_sent": 1})
    pipeline.log("nudge", temp_now_c=now_t)
    return {"ok": True}


def _guard(key: str, prof: dict, deps, force: bool = False) -> dict:
    """45 min after his usual walk time: no reading today means we ask if he is OK,
    and silence alerts family. Silence is the alarm."""
    now = pipeline.now_ist()
    today = deps.store.t.get_item(Key={"PK": f"USER#{key}", "SK": f"MORNING#{now:%Y-%m-%d}"}).get("Item")
    if today and not force:
        pipeline.log("guard", result="checked_in")
        return {"ok": True, "checked_in": True}
    pipeline.log("guard", result="missed_checkin")
    bot._release_pending(key, deps, "missed_checkin")
    bot._start_followup(key, {"follow_up": "missed_checkin", "level": "unknown"},
                        {"systolic": "?", "diastolic": "?"}, now, deps, prof=prof)
    return {"ok": True, "checked_in": False}


# -- Judge web page + API -----------------------------------------------------

def _json(status: int, data) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json; charset=utf-8",
                                              "cache-control": "no-store"},
            "body": json.dumps(data, ensure_ascii=False, default=str)}


def _static(path: str) -> dict:
    rel = path.lstrip("/") or "index.html"
    f = (WEB_DIR / rel).resolve()
    if WEB_DIR not in f.parents or not f.is_file():
        if "." in rel.rsplit("/", 1)[-1]:      # a missing file is a 404, not the home page
            return {"statusCode": 404, "headers": {"content-type": "text/plain; charset=utf-8"}, "body": "Not found"}
        f = WEB_DIR / "index.html"
    ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
    binary = not (ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"))
    data = f.read_bytes()
    headers = {"content-type": ctype + ("; charset=utf-8" if not binary else ""),
               "cache-control": "public, max-age=300" if f.name != "index.html" else "no-cache"}
    if binary:
        return {"statusCode": 200, "headers": headers, "isBase64Encoded": True, "body": base64.b64encode(data).decode()}
    return {"statusCode": 200, "headers": headers, "body": data.decode("utf-8")}


def web(event, _ctx):
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/")
    if not path.startswith("/api/"):
        return _static(path)
    deps = _deps(need_telegram=False)
    ip = event["requestContext"]["http"].get("sourceIp", "?")
    body = {}
    if event.get("body"):
        raw = base64.b64decode(event["body"]) if event.get("isBase64Encoded") else event["body"]
        try:
            body = json.loads(raw)
        except ValueError:
            return _json(400, {"error": "bad json"})
    try:
        if path == "/api/config":
            return _json(200, {"region": REGION, "version": os.environ.get("VERSION", "dev"),
                               "models": [os.environ.get("DHOOP_MODEL_PRIMARY"), os.environ.get("DHOOP_MODEL_FALLBACK")],
                               "voice": voice.VOICE, "bot_username": os.environ.get("BOT_USERNAME", ""),
                               "cities": {k: v[2] for k, v in CITIES.items()}})
        if path == "/api/stats":
            return _json(200, deps.store.stats())
        if path == "/api/forecast":
            city = (event.get("queryStringParameters") or {}).get("city", "patna")
            lat, lon, _name = CITIES.get(city, CITIES["patna"])
            fc = pipeline.weather.fetch_today(lat, lon, pipeline.now_ist())
            return _json(200, {"city": city, "forecast": [{"hour": h.hour, "temp_c": h.temp_c} for h in fc or []],
                               "source": pipeline.weather.SOURCE, "fetched_at": pipeline.now_ist().isoformat()})
        if path == "/api/try" and method == "POST":
            return _try(body, ip, deps)
        if path.startswith("/api/demo/"):
            parts = path.split("/")
            demo_id = parts[3]
            if len(parts) == 4 and method == "GET":
                return _demo_status(demo_id, deps)
            if len(parts) == 5 and parts[4] == "recheck" and method == "POST":
                return _demo_recheck(demo_id, body, ip, deps)
            if len(parts) == 5 and parts[4] == "ack" and method == "POST":
                return _demo_ack(demo_id, deps)
        return _json(404, {"error": "not found"})
    except Exception as e:
        pipeline.log("web_error", path=path, error=type(e).__name__, detail=str(e)[:300])
        return _json(500, {"error": "Something broke on our side. Please try again.", "kind": type(e).__name__})


def _check_from_body(body: dict, ip: str, deps: bot.Deps, is_recheck: bool = False) -> dict:
    if not deps.store.rate_ok(f"ip:{ip}", int(os.environ.get("TRY_LIMIT_PER_IP", "40"))):
        return {"error": "Daily demo limit reached for your network. Please try tomorrow.", "status": 429}
    image = None
    typed = None
    if body.get("image_b64"):
        if not deps.store.rate_ok("global:ai", int(os.environ.get("AI_LIMIT_PER_DAY", "500"))):
            return {"error": "Today's AI reading budget is used up. Type the numbers instead.", "status": 429}
        image = base64.b64decode(body["image_b64"].split(",")[-1])
        if len(image) > 4_000_000:
            return {"error": "Photo too large (max 4 MB).", "status": 413}
    elif body.get("typed"):
        t = body["typed"]
        typed = (int(t[0]), int(t[1]), int(t[2]) if len(t) > 2 and t[2] else None)
    else:
        return {"error": "Send a photo or the numbers.", "status": 400}
    lat, lon, _ = CITIES.get(body.get("city", "patna"), CITIES["patna"])
    now = pipeline.now_ist()
    sim_hour = body.get("sim_hour")
    if sim_hour is not None and not (isinstance(sim_hour, int) and 0 <= sim_hour <= 23):
        return {"error": "sim_hour must be a whole hour from 0 to 23.", "status": 400}
    if sim_hour is not None:      # the judge picks "6 AM" so the demo works at any hour
        now = now.replace(hour=int(sim_hour), minute=0, second=0, microsecond=0)
    res = pipeline.run_check(image=image, typed=typed, lat=lat, lon=lon, now=now,
                             symptoms=body.get("symptoms") or [], is_recheck=is_recheck,
                             clients=deps.clients, channel="web")
    if res.get("audio"):
        res["audio_b64"] = base64.b64encode(res.pop("audio")).decode()
    else:
        res.pop("audio", None)
    if res.get("decision"):       # the 🆘 button lives in the Telegram bot, not on this page
        res["decision"]["card_hi"] = res["decision"]["card_hi"].replace(UNWELL_HI, UNWELL_WEB_HI)
    res["now"] = now.isoformat()
    res["simulated_time"] = sim_hour is not None
    return res


def _try(body: dict, ip: str, deps: bot.Deps) -> dict:
    res = _check_from_body(body, ip, deps)
    if "error" in res:
        return _json(res.pop("status"), res)
    dec = res.get("decision")
    if res["ok"] and dec and dec["follow_up"] in ("recheck_15m", "escalate_now") and deps.cfg.get("state_machine_arn"):
        demo_id = secrets.token_urlsafe(9)
        payload = bot.followup_payload(f"demo-{demo_id}", dec, res["reading"], pipeline.now_ist(),
                                       channel="web", demo_id=demo_id,
                                       **bot.alert_cause(dec, res.get("symptoms", [])))
        deps.store.put_demo(demo_id, {"state": "started", "level": dec["level"], "reading": payload["reading"]})
        ex = deps.clients["sfn"].start_execution(stateMachineArn=deps.cfg["state_machine_arn"],
                                                 name=f"demo-{demo_id}", input=json.dumps(payload))
        deps.store.update_demo(demo_id, execution_arn=ex["executionArn"])
        res["demo_id"] = demo_id
        res["trail"].append({"service": "AWS Step Functions", "verb": "follows up and escalates",
                             "execution": ex["executionArn"].split(":")[-1]})
    return _json(200, res)


def _demo_status(demo_id: str, deps: bot.Deps) -> dict:
    demo = deps.store.get_demo(demo_id)
    if not demo:
        return _json(404, {"error": "demo expired"})
    steps = []
    if demo.get("execution_arn"):
        hist = deps.clients["sfn"].get_execution_history(executionArn=demo["execution_arn"], maxResults=100)
        for ev in hist.get("events", []):
            det = ev.get("stateEnteredEventDetails")
            if det:
                steps.append({"state": det["name"], "at": ev["timestamp"].isoformat()})
            elif ev["type"] in ("ExecutionSucceeded", "ExecutionFailed", "ExecutionTimedOut"):
                steps.append({"state": ev["type"], "at": ev["timestamp"].isoformat()})
    public = {k: v for k, v in demo.items() if k not in ("PK", "SK", "recheck_token", "ack_token", "ttl")}
    public["execution"] = (demo.get("execution_arn") or "").split(":")[-1] or None  # name only, no account ID
    public.pop("execution_arn", None)
    return _json(200, {**public, "steps": steps})


def _demo_recheck(demo_id: str, body: dict, ip: str, deps: bot.Deps) -> dict:
    demo = deps.store.get_demo(demo_id)
    if not demo or not demo.get("recheck_token") or demo.get("state") != "waiting_recheck":
        return _json(409, {"error": "Not waiting for a re-check right now."})
    res = _check_from_body(body, ip, deps, is_recheck=True)
    if "error" in res:
        return _json(res.pop("status"), res)
    if not res["ok"]:
        return _json(200, res)     # unreadable: the state machine keeps waiting
    dec = res["decision"]
    deps.clients["sfn"].send_task_success(taskToken=demo["recheck_token"], output=json.dumps(
        {"level": dec["level"], "reading": f"{res['reading']['systolic']}/{res['reading']['diastolic']}"}))
    deps.store.update_demo(demo_id, state="rechecked", recheck_level=dec["level"])
    return _json(200, res)


def _demo_ack(demo_id: str, deps: bot.Deps) -> dict:
    demo = deps.store.get_demo(demo_id)
    if not demo or not demo.get("ack_token") or demo.get("state") != "family_alerted":
        return _json(409, {"error": "The family hasn't been alerted yet."})
    deps.clients["sfn"].send_task_success(taskToken=demo["ack_token"], output=json.dumps({"acked": True}))
    deps.store.update_demo(demo_id, state="ack_sent")
    return _json(200, {"ok": True})
