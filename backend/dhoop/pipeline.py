"""One morning check, end to end: read -> weather -> decide -> speak.

Shared by the Telegram bot and the judge page, so the demo runs the same code
as the real thing. Returns the decision plus a trail of every AWS call.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from . import decide as d
from . import reader, voice, weather

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist() -> datetime:
    return datetime.now(IST).replace(tzinfo=None)


def log(event: str, **fields):
    """Structured JSON line for CloudWatch Logs Insights, plus EMF metrics for decisions."""
    rec = {"event": event, "ts": datetime.now(IST).isoformat(timespec="seconds"), **fields}
    if event == "decision":
        rec["_aws"] = {"Timestamp": int(time.time() * 1000), "CloudWatchMetrics": [{
            "Namespace": "Dhoop", "Dimensions": [["level", "channel"]],
            "Metrics": [{"Name": "Decisions", "Unit": "Count"}]}]}
        rec["Decisions"] = 1
    print(json.dumps(rec, ensure_ascii=False, default=str))


def run_check(*, image: Optional[bytes] = None, typed: Optional[tuple] = None,
              lat: float, lon: float, now: Optional[datetime] = None,
              forecast: Optional[list] = None, symptoms=(), own_normal: Optional[int] = None,
              is_recheck: bool = False, clients: dict, speak: bool = True,
              channel: str = "telegram", limit=None) -> dict:
    """Returns {"ok", "reading", "decision", "audio", "trail", "forecast", "problem"}."""
    now = now or now_ist()
    trail = []

    # 1. Measure: read the photo (or take typed numbers).
    if typed is not None:
        s, di, p = typed
        read = reader.ReadResult(True, s, di, p, 1.0, "typed", "typed-by-user")
    else:
        read = reader.read_bp(image, bedrock=clients.get("bedrock"), rekognition=clients.get("rekognition"))
    for a in read.attempts:
        trail.append({"service": "Amazon Bedrock" if a.get("path") == "bedrock" else "Amazon Rekognition",
                      "verb": "reads the BP screen", **a})
    if not read.ok:
        log("read_failed", channel=channel, problem=read.problem, attempts=read.attempts)
        return {"ok": False, "problem": read.problem, "retake_hi": reader.retake_message(read.problem),
                "reading": read.to_dict(), "trail": trail}

    # 2. Weather: today's hourly temperature where he lives.
    if forecast is None:
        t0 = time.time()
        forecast = weather.fetch_today(lat, lon, now)
        trail.append({"service": "Open-Meteo (not AWS)", "verb": "hourly temperature",
                      "latency_ms": int((time.time() - t0) * 1000), "ok": forecast is not None})

    # 3. Decide: pure code. The machine's own irregular-heartbeat icon counts like a reported
    # symptom: sit down, no walk, family told (medical review, 17 Dec).
    if read.irregular_beat:
        symptoms = tuple(symptoms) + ("irregular_beat",)
    try:
        dec = d.decide(d.Reading(read.systolic, read.diastolic, read.pulse), now, forecast,
                       symptoms=symptoms, own_normal_systolic=own_normal, is_recheck=is_recheck, limit=limit)
    except d.ImplausibleReading as e:
        log("implausible", channel=channel, error=str(e), reading=read.to_dict())
        bad_typed = typed is not None      # no photo was involved, so don't ask for a new one
        return {"ok": False, "problem": "typed_implausible" if bad_typed else "unreadable",
                "retake_hi": "ये नंबर BP मशीन के नहीं लगते। मशीन देखकर दोबारा लिखिए।" if bad_typed else reader.retake_message(None),
                "reading": read.to_dict(), "trail": trail}
    trail.append({"service": "AWS Lambda", "verb": "decides (rules, not AI)", "rule": dec.rule,
                  "level": dec.level, "rules_checked": dec.rules_checked})

    # 4. Act: speak it in Hindi.
    audio = None
    if speak and clients.get("polly") is not None:
        try:
            audio, meta = voice.speak(dec.speech_hi + " " + d.DISCLAIMER_HI, clients["polly"])
            trail.append({"service": "Amazon Polly", "verb": "speaks Hindi", **meta})
        except Exception as e:
            trail.append({"service": "Amazon Polly", "verb": "speaks Hindi", "error": type(e).__name__})

    log("decision", channel=channel, level=dec.level, rule=dec.rule, read_path=read.path,
        model_id=read.model_id, confidence=read.confidence, systolic=read.systolic,
        diastolic=read.diastolic, pulse=read.pulse, temp_now_c=dec.temp_now_c,
        walk_after_hour=dec.walk_after_hour, temp_at_walk_c=dec.temp_at_walk_c,
        follow_up=dec.follow_up, read_latency_ms=read.latency_ms, irregular_beat=read.irregular_beat,
        high_limit="{}/{}".format(*d.safe_limit(limit)))
    return {"ok": True, "reading": read.to_dict(), "decision": dec.to_dict(), "audio": audio,
            "symptoms": [s for s in symptoms if s in d.SYMPTOMS],
            "trail": trail, "forecast": [{"hour": h.hour, "temp_c": h.temp_c} for h in (forecast or [])]}
