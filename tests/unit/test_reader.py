import json

import pytest

from dhoop.reader import (judge, parse_model_json, parse_rekognition, parse_typed_reading,
                          read_bp, retake_message)

JPEG = b"\xff\xd8\xff" + b"0" * 20


class FakeBedrock:
    """Returns queued replies; an Exception instance is raised instead."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def converse(self, **kw):
        self.calls.append(kw["modelId"])
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return {"output": {"message": {"content": [{"text": r}]}},
                "usage": {"inputTokens": 1500, "outputTokens": 40}}


class FakeRekognition:
    def __init__(self, words):
        self.words = words

    def detect_text(self, Image):
        return {"TextDetections": [
            {"Type": "WORD", "DetectedText": t, "Confidence": c,
             "Geometry": {"BoundingBox": {"Top": top, "Height": h}}}
            for t, top, h, c in self.words]}


def good(s=142, d=91, p=74, conf=0.95):
    return json.dumps({"is_bp_monitor": True, "systolic": s, "diastolic": d, "pulse": p,
                       "confidence": conf, "problem": None})


def test_bedrock_happy_path_logs_model_and_tokens():
    r = read_bp(JPEG, bedrock=FakeBedrock([good()]), models=["m1"], reads=1)
    assert r.ok and (r.systolic, r.diastolic, r.pulse) == (142, 91, 74)
    assert r.path == "bedrock" and r.model_id == "m1"
    assert r.attempts[0]["input_tokens"] == 1500


def test_json_wrapped_in_prose_is_accepted():
    r = read_bp(JPEG, bedrock=FakeBedrock(["Sure! ```json\n" + good() + "\n```"]), models=["m1"], reads=1)
    assert r.ok


def test_bad_json_retries_once_then_next_model():
    fb = FakeBedrock(["nope", "{bad", good(150, 95, 80)])
    r = read_bp(JPEG, bedrock=fb, models=["m1", "m2"], reads=1)
    assert fb.calls == ["m1", "m1", "m2"] and r.ok and r.model_id == "m2"


def test_service_error_skips_to_rekognition():
    fb = FakeBedrock([RuntimeError("Operation not allowed"), RuntimeError("Operation not allowed")])
    rk = FakeRekognition([("12", 0.02, 0.03, 99), ("138", 0.2, 0.25, 97),
                          ("86", 0.5, 0.22, 96), ("70", 0.78, 0.12, 95)])
    r = read_bp(JPEG, bedrock=fb, rekognition=rk, models=["m1", "m2"])
    assert r.ok and r.path == "rekognition" and (r.systolic, r.diastolic, r.pulse) == (138, 86, 70)
    assert [a["path"] for a in r.attempts] == ["bedrock", "bedrock", "rekognition"]


def test_low_confidence_is_not_acted_on():
    r = read_bp(JPEG, bedrock=FakeBedrock([good(conf=0.5)]), models=["m1"], reads=1)
    assert not r.ok and r.problem == "low_confidence"


def test_blurry_photo_asks_for_retake_without_trying_other_models():
    blurry = json.dumps({"is_bp_monitor": True, "systolic": None, "diastolic": None, "pulse": None,
                         "confidence": 0.2, "problem": "blurry"})
    fb = FakeBedrock([blurry])
    r = read_bp(JPEG, bedrock=fb, models=["m1", "m2"], reads=1)
    assert not r.ok and r.problem == "blurry" and fb.calls == ["m1"]
    assert "धुंधली" in retake_message(r.problem)


def test_nothing_available_fails_safely():
    r = read_bp(JPEG)
    assert not r.ok and r.path == "none"


@pytest.mark.parametrize("data", [
    {"is_bp_monitor": True, "systolic": 90, "diastolic": 140, "pulse": 70, "confidence": 0.99},
    {"is_bp_monitor": True, "systolic": 400, "diastolic": 80, "pulse": 70, "confidence": 0.99},
    {"is_bp_monitor": False, "systolic": 120, "diastolic": 80, "pulse": 70, "confidence": 0.99},
])
def test_judge_rejects_impossible_or_non_screens(data):
    assert judge(data)[0] is False


@pytest.mark.parametrize("text", ['{"systolic": 120}', '{"is_bp_monitor": true, "confidence": 2}',
                                  '{"is_bp_monitor": true, "confidence": 0.9, "systolic": "120"}'])
def test_schema_errors_raise(text):
    with pytest.raises(ValueError):
        parse_model_json(text)


def test_rekognition_ignores_small_clock_digits():
    data = parse_rekognition([
        {"Type": "WORD", "DetectedText": "10", "Confidence": 99,
         "Geometry": {"BoundingBox": {"Top": 0.01, "Height": 0.02}}},
        {"Type": "WORD", "DetectedText": "45", "Confidence": 99,
         "Geometry": {"BoundingBox": {"Top": 0.01, "Height": 0.02}}},
        {"Type": "WORD", "DetectedText": "165", "Confidence": 92,
         "Geometry": {"BoundingBox": {"Top": 0.2, "Height": 0.3}}},
        {"Type": "WORD", "DetectedText": "102", "Confidence": 90,
         "Geometry": {"BoundingBox": {"Top": 0.55, "Height": 0.28}}},
        {"Type": "WORD", "DetectedText": "81", "Confidence": 93,
         "Geometry": {"BoundingBox": {"Top": 0.85, "Height": 0.12}}},
        {"Type": "LINE", "DetectedText": "165", "Confidence": 92, "Geometry": {}}])
    assert (data["systolic"], data["diastolic"], data["pulse"]) == (165, 102, 81)


@pytest.mark.parametrize("text,expected", [
    ("140/90 72", (140, 90, 72)), ("140 90", (140, 90, None)),
    ("BP 158 96 pulse 80", (158, 96, 80)), ("90 140", None), ("hello", None)])
def test_typed_reading(text, expected):
    assert parse_typed_reading(text) == expected


# --- the machine's irregular-heartbeat icon (medical review, 17 Dec) -----------

@pytest.mark.parametrize("icon,expect", [(True, True), (False, False), (None, None), ("yes", None), ("absent", None)])
def test_irregular_heartbeat_icon_is_read_but_never_fails_the_reading(icon, expect):
    data = json.loads(good())
    if icon != "absent":
        data["irregular_heartbeat_icon"] = icon
    r = read_bp(JPEG, bedrock=FakeBedrock([json.dumps(data)]), models=["m1"], reads=1)
    assert r.ok and r.irregular_beat is expect


def test_rekognition_cannot_see_icons():
    r = read_bp(JPEG, rekognition=FakeRekognition([("141", 0.2, 0.2, 99), ("103", 0.45, 0.2, 99), ("100", 0.7, 0.15, 99)]))
    assert r.ok and r.path == "rekognition" and r.irregular_beat is None


def test_rekognition_with_only_two_numbers_asks_instead_of_guessing():
    """Real photo, 17 Dec: screen 147/106/92, Rekognition saw only 106 and 92."""
    r = read_bp(JPEG, rekognition=FakeRekognition([("106", 0.45, 0.2, 99), ("92", 0.7, 0.15, 99)]))
    assert not r.ok and r.problem == "unreadable" and r.systolic is None
    assert "लिखकर" in retake_message(r.problem)          # offers typing the numbers


@pytest.mark.parametrize("pulse", [None, 12])
def test_a_reading_without_a_believable_pulse_is_not_trusted(pulse):
    """151/105/80, blurred, came back as a confident 105/80 with no pulse: a lost top row."""
    ok, problem = judge({"is_bp_monitor": True, "systolic": 105, "diastolic": 80, "pulse": pulse,
                                "confidence": 0.95, "problem": None})
    assert not ok and problem == "unreadable"


class _Models:
    """Bedrock stand-in: each model either answers with JSON or raises."""
    def __init__(self, **by_model):
        self.by_model, self.asked = by_model, []

    def converse(self, modelId, **kw):
        self.asked.append(modelId)
        a = self.by_model[modelId]
        if isinstance(a, Exception):
            raise a
        return {"output": {"message": {"content": [{"text": json.dumps(a)}]}}, "usage": {}}


GOOD = {"is_bp_monitor": True, "systolic": 117, "diastolic": 62, "pulse": 64, "confidence": 0.95, "problem": None}


def test_a_weaker_reader_never_guesses_when_the_main_one_cannot_read_it():
    unsure = {**GOOD, "systolic": None, "confidence": 0.3}
    br = _Models(main=unsure, backup=GOOD)
    r = read_bp(b"x", bedrock=br, models=["main", "backup"])
    assert not r.ok and set(br.asked) == {"main"}


def test_the_backup_reads_only_when_the_main_model_is_down():
    br = _Models(main=RuntimeError("throttled"), backup=GOOD)
    r = read_bp(b"x", bedrock=br, models=["main", "backup"])
    assert r.ok and r.model_id == "backup" and set(br.asked) == {"main", "backup"}


class _Sequence:
    """One model whose answers change from call to call."""
    def __init__(self, *answers):
        self.answers = list(answers)

    def converse(self, **kw):
        return {"output": {"message": {"content": [{"text": json.dumps(self.answers.pop())}]}}, "usage": {}}


def test_two_different_readings_of_one_photo_mean_ask_again():
    r = read_bp(b"x", bedrock=_Sequence({**GOOD, "systolic": 141, "diastolic": 110}, {**GOOD, "systolic": 141, "diastolic": 100}),
                models=["main"])
    assert not r.ok and r.problem == "readings_differ" and r.systolic is None


def test_two_matching_readings_are_trusted_at_the_lower_confidence():
    r = read_bp(b"x", bedrock=_Sequence(GOOD, {**GOOD, "confidence": 0.85}), models=["main"])
    assert r.ok and (r.systolic, r.diastolic, r.pulse) == (117, 62, 64) and r.confidence == 0.85
