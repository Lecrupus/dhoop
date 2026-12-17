"""Step Functions task handlers: re-check request, family alerts, notifications."""
from dhoop import bot, flow
from test_bot import ELDER, SON, msg, onboard, tap  # noqa: F401  (fixtures and helpers)
from test_bot import deps  # noqa: F401


def _link_son(deps):
    code = deps.tg.last(ELDER).split("fam_")[1].split()[0]
    bot.handle_update(msg(SON, f"/start fam_{code}"), deps)
    bot.handle_update(tap(SON, f"rel_0_{code}"), deps)


def test_ask_recheck_stores_token_and_asks_in_hindi_with_voice(deps):
    onboard(deps)
    key = deps.key(ELDER)
    flow.handle({"action": "ask_recheck", "token": "T1", "input": {"user": key, "channel": "telegram"}}, deps)
    assert deps.store.pop_token(key, "RECHECK") == "T1"
    assert "दोबारा BP" in deps.tg.last(ELDER) and ELDER in deps.tg.voices


def test_alert_family_uses_the_recheck_reading_and_relation(deps):
    onboard(deps)
    _link_son(deps)
    key = deps.key(ELDER)
    out = flow.handle({"action": "alert_family", "token": "T2", "input": {
        "user": key, "channel": "telegram", "level": "red", "reading": "186/104",
        "recheck": {"level": "red", "reading": "184/102"}, "attempts": {"n": 0}}}, deps)
    assert out["family"] == 1
    alert = deps.tg.last(SON)
    assert "पापा" in alert and "184/102" in alert
    assert deps.tg.buttons(SON) == [[("✅ मैंने कॉल कर लिया", f"ack_{key}")]]
    assert deps.store.pop_token(key, "ESCALATE") == "T2"


def test_alert_with_no_family_tells_the_elder_and_releases_the_workflow(deps):
    onboard(deps)
    flow.handle({"action": "alert_family", "token": "T3", "input": {
        "user": deps.key(ELDER), "channel": "telegram", "level": "red", "reading": "190/112",
        "attempts": {"n": 0}}}, deps)
    assert "/family" in deps.tg.last(ELDER)
    assert deps.clients["sfn"].succeeded == [("T3", {"acked": False, "reason": "no_family"})]


def test_repeat_alert_says_it_is_a_reminder(deps):
    onboard(deps)
    _link_son(deps)
    flow.handle({"action": "alert_family", "token": "T4", "input": {
        "user": deps.key(ELDER), "channel": "telegram", "level": "red", "reading": "186/104",
        "attempts": {"n": 2}}}, deps)
    assert "दोबारा याद दिला रही हूँ: 3" in deps.tg.last(SON)


def test_web_demo_tasks_update_the_demo_record(deps):
    deps.store.put_demo("d1", {"state": "started"})
    flow.handle({"action": "alert_family", "token": "T5", "input": {
        "channel": "web", "demo_id": "d1", "reading": "186/104", "attempts": {"n": 0}}}, deps)
    demo = deps.store.get_demo("d1")
    assert demo["state"] == "family_alerted" and demo["ack_token"] == "T5"
    flow.handle({"action": "notify", "kind": "acked", "input": {"channel": "web", "demo_id": "d1"}}, deps)
    assert deps.store.get_demo("d1")["state"] == "acked"
