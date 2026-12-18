"""When Telegram or AWS fails, the alarm must still go out.

Written after a real failure on 18 Dec 2026, 06:45 IST: Telegram timed out while asking an elder
"are you OK?", and the whole follow-up run died without telling anyone."""
import io
import json
import pathlib
import urllib.error

import pytest

from dhoop import bot, flow, tg
from test_bot import ELDER, SON, deps, msg, onboard, photo, tap  # noqa: F401
from test_flow import _link_son

ASL = json.loads((pathlib.Path(__file__).parents[2] / "infra/followup.asl.json").read_text(encoding="utf-8"))["States"]
WAITS = ["AskForRecheck", "AlertFamily", "WaitForSymptomAnswer", "OnTheWalk", "AskAreYouOk"]


def break_telegram(deps, only=None, error=TimeoutError):
    """Every message (or those to one chat) fails."""
    real = deps.tg.send

    def send(chat_id, *a, **k):
        if only is None or chat_id == only:
            raise error("down")
        return real(chat_id, *a, **k)
    deps.tg.send = send

    def voice(*a, **k):
        raise error("down")
    deps.tg.send_voice = voice


# -- the bot: alarm first, talk second ------------------------------------------

@pytest.mark.parametrize("update,follow_up", [
    (lambda: msg(ELDER, bot.SOS_TEXT), "escalate_now"),
    (lambda: tap(ELDER, "sos"), "escalate_now"),
    (lambda: tap(ELDER, "s_chest_pain"), "escalate_now"),
    (lambda: tap(ELDER, "s_dizzy"), "escalate_now"),
    (lambda: photo(ELDER, 186, 104, 88), "recheck_15m"),
    (lambda: msg(ELDER, "mujhe chakkar aa rahe hai"), "confirm_symptom"),
])
def test_follow_up_starts_even_if_telegram_is_down(deps, update, follow_up):
    onboard(deps)
    break_telegram(deps)
    bot.handle_update(update(), deps)
    assert [s["follow_up"] for s in deps.clients["sfn"].started] == [follow_up]


def test_an_expired_button_tap_still_counts(deps):
    onboard(deps)

    def refuse(*a, **k):
        raise urllib.error.HTTPError("u", 400, "query is too old", {}, io.BytesIO())
    deps.tg.answer_callback = refuse
    assert bot.handle_update(tap(ELDER, "sos"), deps) == "sos"
    assert deps.clients["sfn"].started[0]["reason"] == "sos"


# -- family alerts ----------------------------------------------------------------

def _alert(deps, **inp):
    return flow.handle({"action": "alert_family", "token": "T", "input": {
        "user": deps.key(ELDER), "channel": "telegram", "level": "red", "reading": "186/104",
        "attempts": {"n": 0}, **inp}}, deps)


def test_one_relative_blocking_the_bot_does_not_stop_the_others(deps):
    onboard(deps)
    _link_son(deps)
    bot.handle_update(msg(ELDER, "/family"), deps)
    code = deps.tg.last(ELDER).split("fam_")[1].split()[0]
    bot.handle_update(msg(3003, f"/start fam_{code}"), deps)
    bot.handle_update(tap(3003, f"rel_0_{code}"), deps)
    break_telegram(deps, only=SON)
    assert _alert(deps)["family"] == 1 and "धूप अलर्ट" in deps.tg.last(3003)


def test_an_alert_that_reached_no_one_fails_so_it_is_tried_again(deps):
    onboard(deps)
    _link_son(deps)
    break_telegram(deps)
    with pytest.raises(RuntimeError):
        _alert(deps)


@pytest.mark.parametrize("follow_up,expect,never", [
    ("missed_checkin", "संदेश नहीं पहुँच पा रहा", "जवाब भी नहीं दिया"),
    ("walk_watch", "संदेश नहीं पहुँच पा रहा", "वॉक पर गए थे"),
    ("recheck_15m", "दोबारा नापने का संदेश उन तक नहीं पहुँच पाया", "20 मिनट में दोबारा"),
])
def test_family_is_not_told_he_ignored_a_question_he_never_got(follow_up, expect, never):
    text = flow.family_message({"reading": "186/104", "level": "red", "follow_up": follow_up, "unreachable": {}}, "पापा", 0)
    assert expect in text and never not in text


# -- no family linked: never promise to tell them --------------------------------

def test_no_false_promise_when_no_family_is_linked(deps):
    onboard(deps)
    bot.handle_update(tap(ELDER, "sos"), deps)
    assert "जुड़ा नहीं" in deps.tg.last(ELDER) and "बता रही हूँ" not in deps.tg.last(ELDER)
    flow.handle({"action": "ask", "kind": "ok", "token": "T",
                 "input": {"user": deps.key(ELDER), "channel": "telegram", "follow_up": "missed_checkin"}}, deps)
    assert "/family" in deps.tg.last(ELDER) and "बता दूँगी" not in deps.tg.last(ELDER)


# -- the workflow ----------------------------------------------------------------

@pytest.mark.parametrize("name", WAITS)
def test_every_wait_retries_errors_but_never_a_silence_timeout(name):
    first, rest = ASL[name]["Retry"]
    assert first == {"ErrorEquals": ["States.Timeout"], "MaxAttempts": 0}     # silence is the alarm, not an error
    assert rest["ErrorEquals"] == ["States.ALL"] and rest["MaxAttempts"] >= 3


@pytest.mark.parametrize("name", WAITS)
def test_every_wait_that_cannot_be_delivered_still_leads_to_family(name):
    catch = next(c for c in ASL[name]["Catch"] if c["ErrorEquals"] == ["States.ALL"])
    nxt, seen = catch["Next"], []
    while nxt != "AlertFamily":
        seen.append(nxt)
        nxt = ASL[nxt].get("Next") or ASL[nxt]["Default"]
        assert len(seen) < 6
    assert "Done" not in seen


# -- the safety net ----------------------------------------------------------------

def _dead(deps, **over):
    return {"user": deps.key(ELDER), "channel": "telegram", "follow_up": "missed_checkin", "level": "unknown",
            "reading": "?/?", "attempts": {"n": 0}, "ack_timeout_s": 900, **over}


def test_a_dead_run_restarts_as_a_family_alert(deps):
    onboard(deps)
    assert flow.rescue(_dead(deps), "ev1", "FAILED", deps)["rescued"]
    again = deps.clients["sfn"].started[-1]
    assert again["follow_up"] == "escalate_now" and again["reason"] == "unreachable" and again["rescues"] == 1


@pytest.mark.parametrize("over,reason", [
    ({"follow_up": "escalate_now", "reason": "sos", "level": "emergency"}, "sos"),
    ({"follow_up": "recheck_15m", "level": "red", "reading": "186/104"}, "unreachable_red"),
])
def test_rescue_keeps_the_true_reason(deps, over, reason):
    onboard(deps)
    flow.rescue(_dead(deps, **over), "ev2", "FAILED", deps)
    assert deps.clients["sfn"].started[-1]["reason"] == reason


def test_if_the_workflow_keeps_dying_family_is_told_directly(deps):
    onboard(deps)
    _link_son(deps)
    n = len(deps.clients["sfn"].started)
    assert flow.rescue(_dead(deps, rescues=flow.MAX_RESCUES), "ev3", "FAILED", deps)["rescued"]
    assert len(deps.clients["sfn"].started) == n and "धूप अलर्ट" in deps.tg.last(SON)


def test_rescue_ignores_judge_page_demos(deps):
    assert not flow.rescue({"channel": "web", "demo_id": "x"}, "ev4", "FAILED", deps)["rescued"]


# -- Telegram client ---------------------------------------------------------------

class _Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


@pytest.mark.parametrize("errors,calls,ok", [
    ([TimeoutError("read timed out")], 2, True),
    ([urllib.error.URLError("reset"), TimeoutError()], 3, True),
    ([urllib.error.HTTPError("u", 502, "bad gateway", {}, None)], 2, True),
    ([urllib.error.HTTPError("u", 403, "bot was blocked", {}, None)], 1, False),
    ([TimeoutError()] * 3, 3, False),
])
def test_telegram_retries_only_what_can_recover(monkeypatch, errors, calls, ok):
    seen, queue = [], list(errors)

    def fake(req, timeout):
        seen.append(1)
        if queue:
            raise queue.pop(0)
        return _Reply(b'{"ok": true}')
    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    monkeypatch.setattr(tg.time, "sleep", lambda s: None)
    if ok:
        assert tg.Telegram("t").send(1, "x") == {"ok": True}
    else:
        with pytest.raises(OSError):
            tg.Telegram("t").send(1, "x")
    assert len(seen) == calls


# -- published numbers ---------------------------------------------------------------

def test_a_stranger_who_tries_the_bot_is_not_a_real_elder(deps):
    onboard(deps)
    bot.handle_update(photo(ELDER, 132, 84, 74), deps)
    assert deps.store.stats() == {"visitors": 1}


def test_a_pilot_link_works_once_and_can_upgrade_someone_already_set_up(deps):
    onboard(deps)
    code = deps.store.new_pilot_code()
    assert bot.handle_update(msg(ELDER, f"/start pilot_{code}"), deps) == "pilot_joined"
    assert deps.store.get_profile(deps.key(ELDER))["step"] == "done"
    assert deps.store.stats()["elders_onboarded"] == 1
    assert bot.handle_update(msg(9009, f"/start pilot_{code}"), deps) == "consent_asked"      # used already
    assert not deps.store.get_profile(deps.key(9009)).get("pilot")


def test_family_taps_count_for_the_elder_they_are_about(deps):
    onboard(deps)
    _link_son(deps)
    deps.store.put_token(deps.key(ELDER), "ESCALATE", "T")
    bot.handle_update(tap(SON, f"ack_{deps.key(ELDER)}"), deps)
    assert "family_acks" not in deps.store.stats()
