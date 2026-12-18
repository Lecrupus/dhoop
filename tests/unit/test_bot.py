"""The Telegram conversation, end to end, with DynamoDB (moto) and fake AWS AI clients."""
import io
import json
from datetime import datetime

import boto3
import pytest
from moto import mock_aws

from dhoop import bot, pipeline
from dhoop.decide import HourTemp
from dhoop.store import Store

COLD = [HourTemp(h, t) for h, t in [(5, 7.0), (6, 7.0), (7, 8.5), (8, 10.6), (9, 12.4), (10, 15.0),
                                    (11, 17.8), (12, 19.9), (13, 21.0), (14, 21.4), (15, 20.6)]]
ELDER, SON = 1001, 2002


class FakeTG:
    def __init__(self):
        self.sent, self.voices, self.keyboards = [], [], []

    def send(self, chat_id, text, buttons=None, **kw):
        self.sent.append((chat_id, text, buttons))
        if kw.get("reply_keyboard"):
            self.keyboards.append((chat_id, kw["reply_keyboard"], kw.get("persistent", False)))

    def send_voice(self, chat_id, mp3, caption=""):
        self.voices.append(chat_id)

    def answer_callback(self, *a, **k):
        pass

    def download_file(self, file_id):
        return b"\xff\xd8\xff" + file_id.encode()

    def last(self, chat_id):
        return [t for c, t, _ in self.sent if c == chat_id][-1]

    def buttons(self, chat_id):
        return [b for c, _, b in self.sent if c == chat_id and b][-1]


class FakeBedrock:
    """The 'photo' bytes carry the numbers so tests can choose the reading."""
    def converse(self, modelId, messages, **kw):
        s, d, p, *icon = messages[0]["content"][0]["image"]["source"]["bytes"][3:].decode().split("-")
        return {"output": {"message": {"content": [{"text": json.dumps(
            {"is_bp_monitor": True, "systolic": int(s), "diastolic": int(d), "pulse": int(p),
             "confidence": 0.96, "irregular_heartbeat_icon": icon == ["ihb"], "problem": None})}]}}, "usage": {}}


class FakePolly:
    def synthesize_speech(self, **kw):
        assert kw["VoiceId"] == "Kajal" and kw["LanguageCode"] == "hi-IN"
        return {"AudioStream": io.BytesIO(b"ID3mp3")}


class FakeSFN:
    def __init__(self):
        self.started, self.succeeded = [], []

    def start_execution(self, **kw):
        self.started.append(json.loads(kw["input"]))

    def send_task_success(self, taskToken, output):
        self.succeeded.append((taskToken, json.loads(output)))


class FakeScheduler:
    class exceptions:
        class ConflictException(Exception):
            pass

    def __init__(self):
        self.created = []

    def create_schedule(self, **kw):
        self.created.append(kw)

    def delete_schedule(self, **kw):
        pass


@pytest.fixture
def deps(monkeypatch):
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="ap-southeast-2")
        table = ddb.create_table(TableName="dhoop", BillingMode="PAY_PER_REQUEST",
                                 KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"},
                                            {"AttributeName": "SK", "KeyType": "RANGE"}],
                                 AttributeDefinitions=[{"AttributeName": "PK", "AttributeType": "S"},
                                                       {"AttributeName": "SK", "AttributeType": "S"}])
        monkeypatch.setattr(pipeline.weather, "fetch_today", lambda lat, lon, now: COLD)
        monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 18, 6, 0))
        dp = bot.Deps(tg=FakeTG(), store=Store(table),
                      clients={"bedrock": FakeBedrock(), "polly": FakePolly(), "sfn": FakeSFN(),
                               "scheduler": FakeScheduler()},
                      cfg={"salt": "t", "bot_username": "DhoopTestBot", "state_machine_arn": "arn:sm",
                           "nudge_arn": "arn:nudge", "scheduler_role_arn": "arn:role"})
        yield dp


_uid = [0]


def msg(chat, text=None, **extra):
    _uid[0] += 1
    m = {"chat": {"id": chat}, **extra}
    if text is not None:
        m["text"] = text
    return {"update_id": _uid[0], "message": m}


def tap(chat, data):
    _uid[0] += 1
    return {"update_id": _uid[0], "callback_query": {"id": "cb", "data": data, "message": {"chat": {"id": chat}}}}


def photo(chat, s, d, p, ihb=False):
    return msg(chat, photo=[{"file_id": "small"}, {"file_id": f"{s}-{d}-{p}" + ("-ihb" if ihb else "")}])


def onboard(deps, chat=ELDER, pilot=False):
    start = f"/start pilot_{deps.store.new_pilot_code()}" if pilot else "/start"
    assert bot.handle_update(msg(chat, start), deps) == "consent_asked"
    assert bot.handle_update(tap(chat, "consent_yes"), deps) == "location_asked"
    assert bot.handle_update(msg(chat, location={"latitude": 25.594, "longitude": 85.137}), deps) == "walk_time_asked"
    assert bot.handle_update(tap(chat, "walk_06:00"), deps) == "walk_len_asked"
    assert bot.handle_update(tap(chat, "dur_45"), deps) == "normal_asked"
    assert bot.handle_update(msg(chat, "130 85"), deps) == "family_link_sent"


def test_onboarding_stores_city_level_location_and_schedules_nudge(deps):
    onboard(deps)
    prof = deps.store.get_profile(deps.key(ELDER))
    assert (prof["lat"], prof["lon"], prof["walk_time"], prof["step"]) == (25.6, 85.1, "06:00", "done")
    assert prof["normal_systolic"] == 130
    sched = deps.clients["scheduler"].created[0]
    assert sched["ScheduleExpression"] == "cron(45 5 * * ? *)"
    assert sched["ScheduleExpressionTimezone"] == "Asia/Kolkata"
    assert "fam_" in deps.tg.last(ELDER)


def test_declining_consent_keeps_nothing(deps):
    bot.handle_update(msg(ELDER, "/start"), deps)
    assert bot.handle_update(tap(ELDER, "consent_no"), deps) == "consent_declined"
    assert deps.store.get_profile(deps.key(ELDER)) is None


def test_cold_morning_photo_says_wait_for_sun_with_voice(deps):
    onboard(deps, pilot=True)
    assert bot.handle_update(photo(ELDER, 132, 84, 74), deps) == "decision:yellow"
    card = [t for c, t, _ in deps.tg.sent if c == ELDER and "धूप आने दीजिए" in t]
    assert card and "132/84" in card[0]
    assert deps.tg.voices == [ELDER]
    started = deps.clients["sfn"].started[0]
    # Walk watch: wait for 9 AM sun, then "walk now, tap when back"; silence -> "are you OK?" -> family
    assert started["follow_up"] == "walk_watch" and started["walk_at"] == "2026-12-18T03:30:00Z"
    assert started["walk_timeout_s"] == (45 + 20) * 60 and started["walk_time_hi"] == "9:00"
    stats = deps.store.stats()
    assert stats["readings"] == 1 and stats["mornings"] == 1 and stats["level_yellow"] == 1
    assert stats["warmer_walks_n"] == 1 and stats["warmer_walks_sum_c"] == pytest.approx(5.4)


def test_red_starts_recheck_and_second_red_goes_back_to_the_same_execution(deps):
    onboard(deps)
    assert bot.handle_update(photo(ELDER, 186, 104, 88), deps) == "decision:red"
    assert deps.clients["sfn"].started[-1]["follow_up"] == "recheck_15m"
    # The state machine's ask_recheck step stores a task token...
    deps.store.put_token(deps.key(ELDER), "RECHECK", "tok-1")
    assert bot.handle_update(photo(ELDER, 184, 102, 86), deps) == "decision:red"
    assert deps.clients["sfn"].succeeded == [("tok-1", {"level": "red", "reading": "184/102"})]
    assert len(deps.clients["sfn"].started) == 1      # no second execution
    assert "परिवार" in [t for c, t, _ in deps.tg.sent if c == ELDER and "दूसरी बार" in t][0]


def test_family_link_and_ack_completes_the_escalation(deps):
    onboard(deps)
    link = deps.tg.last(ELDER)
    code = link.split("fam_")[1].split()[0]
    assert bot.handle_update(msg(SON, f"/start fam_{code}"), deps) == "family_consent_asked"
    assert bot.handle_update(tap(SON, f"rel_0_{code}"), deps) == "family_linked"
    elder = deps.store.get_profile(deps.key(ELDER))
    assert elder["family"] == [deps.key(SON)]
    # The link is one-time.
    assert bot.handle_update(tap(SON, f"rel_0_{code}"), deps) == "family_code_invalid"
    deps.store.put_token(deps.key(ELDER), "ESCALATE", "tok-esc")
    assert bot.handle_update(tap(SON, f"ack_{deps.key(ELDER)}"), deps) == "family_acked"
    assert deps.clients["sfn"].succeeded == [("tok-esc", {"acked": True})]


def test_symptom_button_is_an_emergency_even_without_a_reading(deps):
    onboard(deps)
    assert bot.handle_update(tap(ELDER, "sym"), deps) == "symptoms_asked"
    assert bot.handle_update(tap(ELDER, "s_chest_pain"), deps) == "decision:emergency"
    assert "112" in deps.tg.last(ELDER)
    assert deps.clients["sfn"].started[-1]["follow_up"] == "escalate_now"


def test_dizzy_button_means_sit_down_and_family_not_112(deps):
    onboard(deps)
    assert bot.handle_update(tap(ELDER, "s_dizzy"), deps) == "decision:red"
    assert "बैठ जाइए" in deps.tg.last(ELDER) and "🔴" in deps.tg.last(ELDER)
    started = deps.clients["sfn"].started[-1]
    assert started["follow_up"] == "escalate_now" and started["reason"] == "stop_walk"


def test_typed_numbers_work_when_the_photo_fails(deps):
    onboard(deps)
    assert bot.handle_update(msg(ELDER, "126 80 70"), deps) == "decision:yellow"  # cold at 6 AM


def test_duplicate_updates_are_ignored(deps):
    u = msg(ELDER, "/start")
    assert bot.handle_update(u, deps) == "consent_asked"
    assert bot.handle_update(u, deps) == "duplicate"


def test_delete_erases_everything(deps):
    onboard(deps)
    bot.handle_update(photo(ELDER, 132, 84, 74), deps)
    assert bot.handle_update(msg(ELDER, "/delete"), deps) == "deleted"
    assert deps.store.get_profile(deps.key(ELDER)) is None
    assert deps.store.recent_readings(deps.key(ELDER)) == []


class FakeTranscribe:
    def __init__(self, text):
        self.text, self.jobs = text, {}

    def start_transcription_job(self, **kw):
        assert kw["LanguageCode"] == "hi-IN" and kw["MediaFormat"] == "ogg"
        self.jobs[kw["TranscriptionJobName"]] = kw

    def get_transcription_job(self, TranscriptionJobName):
        return {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}}


class FakeS3:
    def __init__(self, transcribe):
        self.objects, self.tr = {}, transcribe

    def put_object(self, Bucket, Key, Body, **kw):
        self.objects[Key] = Body

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(json.dumps({"results": {"transcripts": [{"transcript": self.tr.text}]}}).encode())}


def _voice_deps(deps, text):
    tr = FakeTranscribe(text)
    deps.clients.update({"transcribe": tr, "s3": FakeS3(tr)})
    deps.cfg["bucket"] = "b"
    return deps


def test_voice_note_with_symptom_asks_to_confirm_and_silence_would_alert_family(deps):
    onboard(deps)
    _voice_deps(deps, "आज सुबह से सीने में दर्द है और साँस फूल रही है")
    assert bot.handle_update(msg(ELDER, voice={"file_id": "v1"}), deps) == "heard:chest_pain,breathless"
    waiting = deps.clients["sfn"].started[-1]           # waits 3 min for his tap; silence -> family
    assert waiting["follow_up"] == "confirm_symptom" and waiting["confirm_timeout_s"] == 180
    assert "सीने में दर्द" in waiting["heard"]
    codes = [b[0][1] for b in deps.tg.buttons(ELDER)]
    assert codes == ["s_chest_pain", "s_breathless", "s_none"]
    assert bot.handle_update(tap(ELDER, "s_chest_pain"), deps) == "decision:emergency"
    assert deps.clients["sfn"].started[-1]["follow_up"] == "escalate_now"


def test_voice_note_without_symptoms_offers_the_button(deps):
    onboard(deps)
    _voice_deps(deps, "आज ठंड बहुत है")
    assert bot.handle_update(msg(ELDER, voice={"file_id": "v2"}), deps) == "heard:none"
    assert "मैंने सुना" in deps.tg.last(ELDER)


def test_testers_are_counted_apart_from_real_elders(deps):
    onboard(deps, pilot=True)
    assert deps.store.stats()["elders_onboarded"] == 1
    assert bot.handle_update(msg(ELDER, "/test"), deps) == "tester_on"
    bot.handle_update(photo(ELDER, 132, 84, 74), deps)
    real = deps.store.stats()
    assert real.get("elders_onboarded") == 0 and "readings" not in real


def test_late_morning_reading_does_not_claim_a_warmer_walk(deps, monkeypatch):
    onboard(deps, pilot=True)                                   # usual walk 06:00
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 18, 8, 0))
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)   # grade 2 at 8 AM -> walk at 9
    assert "warmer_walks_n" not in deps.store.stats()


def test_dizziness_in_a_voice_note_is_a_warning_sign(deps):
    onboard(deps)
    _voice_deps(deps, "मुझे बहुत चक्कर आ रहा है")
    assert bot.handle_update(msg(ELDER, voice={"file_id": "v3"}), deps) == "heard:dizzy"


def test_saying_no_to_the_heard_symptom_ends_the_wait_without_alerting(deps):
    from dhoop import flow
    onboard(deps)
    _voice_deps(deps, "सीने में दर्द तो नहीं है")
    bot.handle_update(msg(ELDER, voice={"file_id": "v4"}), deps)
    flow.handle({"action": "ask", "kind": "confirm", "token": "tok-c",
                 "input": deps.clients["sfn"].started[-1]}, deps)
    n = len(deps.clients["sfn"].started)
    assert bot.handle_update(tap(ELDER, "s_none"), deps)
    assert ("tok-c", {"confirmed": False}) in deps.clients["sfn"].succeeded
    assert len(deps.clients["sfn"].started) == n          # no new escalation


def test_sos_button_alerts_family_in_one_tap_and_speaks(deps):
    onboard(deps)
    assert (ELDER, [[{"text": bot.SOS_TEXT}]], True) in deps.tg.keyboards   # always on screen
    deps.tg.voices.clear()
    assert bot.handle_update(msg(ELDER, bot.SOS_TEXT), deps) == "sos"
    started = deps.clients["sfn"].started[-1]
    assert started["follow_up"] == "escalate_now" and started["reason"] == "sos"
    assert deps.tg.voices == [ELDER] and "बैठ जाइए" in deps.tg.last(ELDER)


def test_walk_check_in_back_button_ends_the_watch(deps):
    from dhoop import flow
    onboard(deps)
    bot.handle_update(photo(ELDER, 124, 80, 70), deps)
    inp = deps.clients["sfn"].started[-1]
    flow.handle({"action": "ask", "kind": "walk", "token": "tok-w", "input": inp}, deps)
    assert [b[0][1] for b in deps.tg.buttons(ELDER)] == ["back", "nowalk"]
    assert bot.handle_update(tap(ELDER, "back"), deps) == "back"
    assert ("tok-w", {"returned": True}) in deps.clients["sfn"].succeeded


def test_a_new_reading_releases_the_old_walk_watch(deps):
    from dhoop import flow
    onboard(deps)
    bot.handle_update(photo(ELDER, 124, 80, 70), deps)
    flow.handle({"action": "ask", "kind": "walk", "token": "tok-old",
                 "input": deps.clients["sfn"].started[-1]}, deps)
    bot.handle_update(photo(ELDER, 126, 82, 71), deps)
    assert ("tok-old", {"released": "new_reading"}) in deps.clients["sfn"].succeeded


def test_onboarding_creates_nudge_and_missed_checkin_guard(deps):
    onboard(deps)
    made = {c["Name"].split("-")[0]: c for c in deps.clients["scheduler"].created}
    assert made["nudge"]["ScheduleExpression"] == "cron(45 5 * * ? *)"
    assert made["guard"]["ScheduleExpression"] == "cron(45 6 * * ? *)"
    assert json.loads(made["guard"]["Target"]["Input"])["kind"] == "guard"


def test_guard_starts_missed_checkin_only_when_no_reading_today(deps, monkeypatch):
    from dhoop import handlers
    onboard(deps)
    key = deps.key(ELDER)
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 18, 6, 45))
    assert handlers._guard(key, deps.store.get_profile(key), deps)["checked_in"] is False
    assert deps.clients["sfn"].started[-1]["follow_up"] == "missed_checkin"
    bot.handle_update(photo(ELDER, 124, 80, 70), deps)
    n = len(deps.clients["sfn"].started)
    assert handlers._guard(key, deps.store.get_profile(key), deps)["checked_in"] is True
    assert len(deps.clients["sfn"].started) == n


def test_demo_timers_need_a_test_profile_and_are_labelled(deps, monkeypatch):
    from dhoop import flow
    onboard(deps)
    assert bot.handle_update(msg(ELDER, "/demo"), deps) == "demo_needs_test"
    bot.handle_update(msg(ELDER, "/test"), deps)
    assert bot.handle_update(msg(ELDER, "/demo"), deps) == "demo_on"
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 18, 14, 0))   # filming in the afternoon
    bot.handle_update(photo(ELDER, 124, 80, 70), deps)
    inp = deps.clients["sfn"].started[-1]
    assert inp["follow_up"] == "walk_watch" and inp["walk_timeout_s"] == 60 and inp["demo_speed"]
    flow.handle({"action": "ask", "kind": "walk", "token": "t", "input": inp}, deps)
    assert "🎬 डेमो टाइमर" in deps.tg.last(ELDER)


def test_did_you_wait_is_asked_only_when_the_walk_was_moved_later(deps, monkeypatch):
    from dhoop import flow
    onboard(deps)
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)          # 6 AM, 7 C -> walk after 9
    flow.handle({"action": "ask", "kind": "walk", "token": "t1", "input": deps.clients["sfn"].started[-1]}, deps)
    bot.handle_update(tap(ELDER, "back"), deps)
    assert "धूप निकलने के बाद" in deps.tg.last(ELDER)
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 18, 11, 0))   # already warm
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)
    flow.handle({"action": "ask", "kind": "walk", "token": "t2", "input": deps.clients["sfn"].started[-1]}, deps)
    bot.handle_update(tap(ELDER, "back"), deps)
    assert "धूप निकलने के बाद" not in deps.tg.last(ELDER)


def test_typed_hinglish_symptom_gets_the_same_confirm_flow(deps):
    onboard(deps)
    assert bot.handle_update(msg(ELDER, "mujhe chakkar aa rhe hai"), deps) == "heard:dizzy"
    assert "आपने लिखा" in deps.tg.last(ELDER)
    assert deps.clients["sfn"].started[-1]["follow_up"] == "confirm_symptom"


# --- alert fatigue (17 Dec review): his reply ends "he's gone quiet" alerts ----

def _link_son(deps):
    onboard(deps)
    code = deps.tg.last(ELDER).split("fam_")[1].split()[0]
    bot.handle_update(msg(SON, f"/start fam_{code}"), deps)
    bot.handle_update(tap(SON, f"rel_0_{code}"), deps)


def _family_alerted(deps, **inp):
    from dhoop import flow
    flow.handle({"action": "alert_family", "token": "tok-fam", "input": {
        "user": deps.key(ELDER), "channel": "telegram", "reading": "124/80", "attempts": {"n": 1}, **inp}}, deps)


@pytest.mark.parametrize("inp,how", [
    ({"follow_up": "walk_watch", "walk_time_hi": "9:00"}, lambda: msg(ELDER, "ghar aa gaya")),
    ({"follow_up": "missed_checkin"}, lambda: photo(ELDER, 132, 84, 72)),
    ({"follow_up": "missed_checkin"}, lambda: tap(ELDER, "ok_fine")),
])
def test_his_reply_ends_a_silence_alert_and_tells_family(deps, inp, how):
    _link_son(deps)
    _family_alerted(deps, **inp)
    bot.handle_update(how(), deps)
    assert ("tok-fam", {"acked": False, "replied": True}) in deps.clients["sfn"].succeeded
    assert deps.store.get_token(deps.key(ELDER), "ESCALATE") is None
    assert any(c == SON and "जवाब दे दिया" in t for c, t, _ in deps.tg.sent)


@pytest.mark.parametrize("inp", [
    {"level": "red", "reading": "186/104"},                       # BP still high
    {"reason": "sos"},
    {"follow_up": "confirm_symptom", "heard": "chakkar"},         # reported a symptom
    {"reason": "stop_walk", "symptom_hi": "बुखार"},
])
def test_red_sos_and_symptom_alerts_keep_going_until_family_taps(deps, inp):
    _link_son(deps)
    _family_alerted(deps, **inp)
    bot.handle_update(msg(ELDER, "theek hoon"), deps)
    assert not any(tok == "tok-fam" for tok, _ in deps.clients["sfn"].succeeded)
    assert deps.store.get_token(deps.key(ELDER), "ESCALATE")["token"] == "tok-fam"
    assert not any(c == SON and "जवाब दे दिया" in t for c, t, _ in deps.tg.sent)


def test_irregular_heartbeat_icon_on_the_photo_means_sit_down_and_family(deps):
    onboard(deps)
    assert bot.handle_update(photo(ELDER, 132, 84, 88, ihb=True), deps) == "decision:red"
    card = [t for c, t, _ in deps.tg.sent if c == ELDER and "बैठ जाइए" in t][-1]
    assert "अनियमित धड़कन" in card and "पढ़ा गया: 132/84" in card
    started = deps.clients["sfn"].started[-1]
    assert started["follow_up"] == "escalate_now" and started["reason"] == "stop_walk"
    assert "अनियमित धड़कन" in started["symptom_hi"]
    item = deps.store.recent_readings(deps.key(ELDER), 1)[0]
    assert item["irregular_beat"] is True and item["rule"] == "R1B_STOP_WALK"


def test_no_icon_is_an_ordinary_reading(deps):
    onboard(deps)
    assert bot.handle_update(photo(ELDER, 132, 84, 72), deps) != "decision:red"
    assert deps.store.recent_readings(deps.key(ELDER), 1)[0]["irregular_beat"] is False


def test_a_doctor_can_have_the_limit_lowered_and_it_changes_his_answer(deps):
    onboard(deps)
    key = deps.key(ELDER)
    assert bot.handle_update(msg(ELDER, "/limit"), deps) == "limit_asked"
    assert [b[0][1] for b in deps.tg.buttons(ELDER)] == ["lim_160_100", "lim_150_95", "lim_140_90"]
    assert bot.handle_update(tap(ELDER, "lim_140_90"), deps) == "limit_set"
    assert deps.store.get_profile(key)["high_limit"] == [140, 90]
    bot.handle_update(msg(ELDER, "142 84 72"), deps)
    assert deps.store.recent_readings(key, 1)[0]["rule"].startswith("R4")
    bot.handle_update(tap(ELDER, "lim_200_120"), deps)        # a forged button can't raise it
    assert deps.store.get_profile(key)["high_limit"] == [160, 100]


def test_limit_needs_setup_first(deps):
    assert bot.handle_update(msg(ELDER, "/limit"), deps) == "limit_needs_start"


# -- the public "first real morning" card ---------------------------------------

def test_first_morning_is_shown_only_after_his_yes_and_never_with_numbers(deps):
    onboard(deps, pilot=True)
    assert [b[0][1] for b in deps.tg.buttons(ELDER)] == ["share_yes", "share_no"]
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)
    assert "first_morning" not in deps.store.stats()               # no answer is not a yes
    assert bot.handle_update(tap(ELDER, "share_yes"), deps) == "share_yes"
    card = deps.store.stats()["first_morning"]
    assert card == {"date": "2026-12-18", "time": "06:00", "level": "yellow", "bp_level": "high", "from_photo": True,
                    "usual_hour": 6, "temp_usual_c": 7, "walk_after_hour": 9, "temp_walk_c": 12.4, "warmer_c": 5.4, "waited": None}
    assert "164" not in json.dumps(card) and deps.key(ELDER) not in json.dumps(deps.store.stats())
    bot.handle_update(tap(ELDER, "waited_yes"), deps)
    assert deps.store.stats()["first_morning"]["waited"] is True
    bot.handle_update(tap(ELDER, "share_no"), deps)
    assert "first_morning" not in deps.store.stats()


def test_first_morning_stays_the_first_and_leaves_with_delete(deps):
    onboard(deps, pilot=True)
    onboard(deps, chat=3003, pilot=True)
    bot.handle_update(tap(ELDER, "share_yes"), deps)
    bot.handle_update(tap(3003, "share_yes"), deps)
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)
    bot.handle_update(photo(3003, 124, 80, 70), deps)
    assert deps.store.stats()["first_morning"]["bp_level"] == "high"
    bot.handle_update(msg(3003, "/delete"), deps)
    assert "first_morning" in deps.store.stats()
    bot.handle_update(msg(ELDER, "/delete"), deps)
    assert "first_morning" not in deps.store.stats()


def test_a_midnight_try_or_a_tester_is_not_a_real_morning(deps, monkeypatch):
    onboard(deps, pilot=True)
    bot.handle_update(tap(ELDER, "share_yes"), deps)
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 19, 0, 20))
    bot.handle_update(photo(ELDER, 164, 96, 78), deps)
    stats = deps.store.stats()
    assert stats["readings"] == 1 and "mornings" not in stats and "first_morning" not in stats
    onboard(deps, chat=3003)                                         # a visitor is never asked, and can't opt in
    bot.handle_update(tap(3003, "share_yes"), deps)
    monkeypatch.setattr(pipeline, "now_ist", lambda: datetime(2026, 12, 19, 6, 0))
    bot.handle_update(photo(3003, 164, 96, 78), deps)
    assert "first_morning" not in deps.store.stats()
