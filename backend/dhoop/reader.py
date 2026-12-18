"""Read a photo of a home BP machine's screen.

Primary: Qwen3-VL on Amazon Bedrock (Converse API, vision) returns schema-checked JSON. It was
chosen by benchmark (eval/): Nova Lite, Nova Pro and Rekognition all confuse LCD digits such as 7 and 1.
Every photo is read twice, at the same time, and both readings must match: the benchmark's one misread
(110 as 100) was random, and a second look catches random slips.
If the primary says it can't read the screen, we ask for a new photo: a weaker reader must not guess.
Nova Lite, then Rekognition DetectText, are used only when the primary is down or returns nonsense.
Every result says which path produced it, its confidence, latency and model ID.
If nothing is confident, the caller asks for a new photo. Nothing is guessed.
"""
from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict, field
from typing import Any, Optional

from .decide import PLAUSIBLE

MIN_CONFIDENCE = 0.80

PROMPT = """You are reading the LCD screen of a home blood-pressure monitor in a photo.
Return ONLY a JSON object, no other text:
{"is_bp_monitor": true|false,
 "systolic": int|null, "diastolic": int|null, "pulse": int|null,
 "confidence": number between 0 and 1,
 "irregular_heartbeat_icon": true|false|null,
 "problem": null | "blurry" | "glare" | "cut_off" | "not_a_bp_screen" | "no_reading_shown"}
Rules:
- systolic is usually the top/largest number (often labelled SYS or mmHg), diastolic the second (DIA), pulse the third (PUL or a heart symbol).
- Ignore the date, time, memory number and battery icons.
- If any digit is unreadable, set that value to null and lower confidence. Never guess a digit.
- confidence is how sure you are that all three numbers are exactly right.
- irregular_heartbeat_icon: true only if the screen clearly shows the machine's irregular-heartbeat
  warning (a heart symbol with a wave, zigzag or pulse line inside it, or the words IHB, IRREGULAR or
  ARRHYTHMIA). A plain heart or heart outline that only marks the pulse row is NOT it: false.
  If you cannot tell, null."""


@dataclass
class ReadResult:
    ok: bool
    systolic: Optional[int] = None
    diastolic: Optional[int] = None
    pulse: Optional[int] = None
    confidence: float = 0.0
    path: str = ""                 # bedrock | rekognition | none
    model_id: str = ""
    latency_ms: int = 0
    problem: Optional[str] = None
    attempts: list = field(default_factory=list)
    irregular_beat: Optional[bool] = None   # the machine's irregular-heartbeat icon (Bedrock only)

    def to_dict(self) -> dict:
        return asdict(self)


def _plausible(name: str, v: Any) -> bool:
    lo, hi = PLAUSIBLE[name]
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def parse_model_json(text: str) -> dict:
    """Extract and schema-check the model's JSON. Raises ValueError if it doesn't fit."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError("reply is not an object")
    conf = data.get("confidence")
    if not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise ValueError("confidence missing or out of range")
    for key in ("systolic", "diastolic", "pulse"):
        v = data.get(key)
        if v is not None and not (isinstance(v, int) and not isinstance(v, bool)):
            if isinstance(v, float) and v.is_integer():
                data[key] = int(v)
            else:
                raise ValueError(f"{key} is not an integer")
    if not isinstance(data.get("is_bp_monitor"), bool):
        raise ValueError("is_bp_monitor missing")
    if not isinstance(data.get("irregular_heartbeat_icon"), bool):
        data["irregular_heartbeat_icon"] = None      # optional: unknown, never a reason to fail
    return data


def judge(data: dict) -> tuple[bool, Optional[str]]:
    """Is this reading good enough to act on? Returns (ok, problem)."""
    if not data.get("is_bp_monitor"):
        return False, data.get("problem") or "not_a_bp_screen"
    s, d = data.get("systolic"), data.get("diastolic")
    if not (_plausible("systolic", s) and _plausible("diastolic", d)) or s <= d:
        return False, data.get("problem") or "unreadable"
    # Every home machine shows three numbers. If one is missing we may have lost a row and slid the
    # others up: both Nova models read a blurred 151/105/80 as a confident 105/80 (18 Dec benchmark),
    # and Rekognition did the same on a real photo. Three numbers, or ask again.
    if not _plausible("pulse", data.get("pulse")):
        return False, data.get("problem") or "unreadable"
    if data.get("confidence", 0) < MIN_CONFIDENCE:
        return False, data.get("problem") or "low_confidence"
    return True, None


def _image_format(image: bytes) -> str:
    if image[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if image[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "webp"
    return "jpeg"


def read_with_bedrock(image: bytes, model_id: str, client) -> tuple[dict, dict]:
    t0 = time.time()
    resp = client.converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [
            {"image": {"format": _image_format(image), "source": {"bytes": image}}},
            {"text": PROMPT}]}],
        inferenceConfig={"maxTokens": 200, "temperature": 0},
    )
    text = "".join(c.get("text", "") for c in resp["output"]["message"]["content"])
    meta = {"model_id": model_id, "latency_ms": int((time.time() - t0) * 1000),
            "input_tokens": resp.get("usage", {}).get("inputTokens"),
            "output_tokens": resp.get("usage", {}).get("outputTokens")}
    return parse_model_json(text), meta


NUMBERS = ("systolic", "diastolic", "pulse")


def read_with_agreement(image: bytes, model_id: str, client, reads: int = 2) -> tuple[dict, dict]:
    """The same photo, read `reads` times at once. Different numbers means we don't know: ask again."""
    if reads < 2:
        return read_with_bedrock(image, model_id, client)
    with ThreadPoolExecutor(reads) as ex:
        got = list(ex.map(lambda _: read_with_bedrock(image, model_id, client), range(reads)))
    data, meta = dict(got[0][0]), dict(got[0][1])
    meta["latency_ms"] = max(m["latency_ms"] for _, m in got)
    for k in ("input_tokens", "output_tokens"):
        meta[k] = sum(m[k] or 0 for _, m in got)
    meta["reads"] = reads
    for other, _ in got[1:]:
        data["confidence"] = min(data["confidence"], other["confidence"])
        if data.get("irregular_heartbeat_icon") != other.get("irregular_heartbeat_icon"):
            data["irregular_heartbeat_icon"] = None
        if any(data.get(k) != other.get(k) for k in NUMBERS):
            data.update(systolic=None, diastolic=None, pulse=None, problem="readings_differ")
    return data, meta


def parse_rekognition(detections: list) -> dict:
    """Turn Rekognition WORD detections into a reading.

    BP screens stack SYS over DIA over PULSE; we take numeric words of 2-3 digits,
    sorted top to bottom, and fit them to the three slots.
    """
    nums = []
    for det in detections:
        if det.get("Type") != "WORD":
            continue
        txt = det.get("DetectedText", "").strip()
        if not re.fullmatch(r"\d{2,3}", txt):
            continue
        box = det.get("Geometry", {}).get("BoundingBox", {})
        nums.append((box.get("Top", 0.0), box.get("Height", 0.0), int(txt), det.get("Confidence", 0.0)))
    nums.sort(key=lambda n: n[0])
    # Prefer the three tallest digit groups (the big LCD numbers), keep vertical order.
    big = sorted(sorted(nums, key=lambda n: -n[1])[:3], key=lambda n: n[0])
    vals = [n[2] for n in big]
    confs = [n[3] / 100 for n in big]
    # All three big numbers, or nothing. With only two, we can't tell whether we have SYS/DIA
    # or DIA/PULSE: on a real photo (17 Dec) Rekognition missed "147" and 147/106/92 came out
    # as a confident 106/92. A wrong-but-confident reading is worse than asking him to type.
    data = {"is_bp_monitor": len(vals) >= 2, "systolic": None, "diastolic": None, "pulse": None,
            "confidence": round(min(confs) * 0.9, 3) if confs else 0.0, "problem": None}
    if len(vals) == 3:
        data["systolic"], data["diastolic"], data["pulse"] = vals
    else:
        data["problem"] = "unreadable"
    return data


def read_bp(image: bytes, bedrock=None, rekognition=None,
            models: Optional[list] = None, reads: int = 2) -> ReadResult:
    """Read the screen. Moves to the next reader only if this one fails to answer."""
    models = models if models is not None else [
        m for m in (os.environ.get("DHOOP_MODEL_PRIMARY", "qwen.qwen3-vl-235b-a22b"),
                    os.environ.get("DHOOP_MODEL_FALLBACK", "amazon.nova-lite-v1:0"))
        if m]
    attempts: list = []
    t_start = time.time()
    last_problem: Optional[str] = None

    if bedrock is not None:
        for model_id in models:
            for _try in range(2):
                try:
                    data, meta = read_with_agreement(image, model_id, bedrock, reads)
                except ValueError as e:      # bad JSON / schema: retry once
                    attempts.append({"path": "bedrock", "model_id": model_id, "error": f"schema: {e}"})
                    continue
                except Exception as e:       # service error (blocked, throttled, timeout)
                    attempts.append({"path": "bedrock", "model_id": model_id,
                                     "error": type(e).__name__ + ": " + str(e)[:160]})
                    break                    # don't retry the same model on a service error
                ok, problem = judge(data)
                attempts.append({"path": "bedrock", **meta, "ok": ok, "problem": problem,
                                 "confidence": data.get("confidence")})
                if ok:
                    return ReadResult(True, data["systolic"], data["diastolic"], data.get("pulse"),
                                      float(data["confidence"]), "bedrock", model_id,
                                      int((time.time() - t_start) * 1000), None, attempts,
                                      irregular_beat=data.get("irregular_heartbeat_icon"))
                # "I can't read this" is an answer, not a failure: ask for a new photo.
                return ReadResult(False, path="bedrock", model_id=model_id, problem=problem,
                                  confidence=float(data.get("confidence") or 0),
                                  latency_ms=int((time.time() - t_start) * 1000), attempts=attempts)

    if rekognition is not None:
        t0 = time.time()
        try:
            resp = rekognition.detect_text(Image={"Bytes": image})
            data = parse_rekognition(resp.get("TextDetections", []))
            ok, problem = judge(data)
            attempts.append({"path": "rekognition", "model_id": "rekognition:DetectText",
                             "latency_ms": int((time.time() - t0) * 1000), "ok": ok,
                             "problem": problem, "confidence": data.get("confidence")})
            if ok:
                return ReadResult(True, data["systolic"], data["diastolic"], data.get("pulse"),
                                  float(data["confidence"]), "rekognition", "rekognition:DetectText",
                                  int((time.time() - t_start) * 1000), None, attempts)
            last_problem = problem
        except Exception as e:
            attempts.append({"path": "rekognition", "error": type(e).__name__ + ": " + str(e)[:160]})

    return ReadResult(False, path="none", problem=last_problem or "unreadable",
                      latency_ms=int((time.time() - t_start) * 1000), attempts=attempts)


RETAKE_HINDI = {
    "blurry": "फ़ोटो धुंधली है। फ़ोन को स्थिर रखकर, थोड़ा पास से दोबारा फ़ोटो भेजिए।",
    "glare": "स्क्रीन पर चमक आ रही है। फ़ोन को थोड़ा तिरछा करके दोबारा फ़ोटो भेजिए।",
    "cut_off": "पूरी स्क्रीन फ़ोटो में नहीं आई। पूरी स्क्रीन दिखे, ऐसी फ़ोटो भेजिए।",
    "not_a_bp_screen": "यह BP मशीन की स्क्रीन नहीं लग रही। BP नापने के बाद मशीन की स्क्रीन की फ़ोटो भेजिए।",
    "no_reading_shown": "स्क्रीन पर नंबर नहीं दिख रहे। BP नापने के बाद, नंबर आने पर फ़ोटो लीजिए।",
}
RETAKE_DEFAULT = "नंबर साफ़ नहीं पढ़ पाई। रोशनी में, सीधी फ़ोटो दोबारा भेजिए। या नंबर लिखकर भेजिए, जैसे: 140 90 72"


def retake_message(problem: Optional[str]) -> str:
    return RETAKE_HINDI.get(problem or "", RETAKE_DEFAULT)


def parse_typed_reading(text: str) -> Optional[tuple]:
    """'140/90 72', '140 90', 'BP 140 90 pulse 72' -> (140, 90, 72|None)."""
    nums = [int(n) for n in re.findall(r"\d{2,3}", text)]
    if len(nums) < 2:
        return None
    s, d = nums[0], nums[1]
    p = nums[2] if len(nums) > 2 else None
    if not (_plausible("systolic", s) and _plausible("diastolic", d)) or s <= d:
        return None
    if p is not None and not _plausible("pulse", p):
        p = None
    return s, d, p
