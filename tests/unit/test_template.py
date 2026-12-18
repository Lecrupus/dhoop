"""Infra checks for bugs that unit tests with fake clients can't see."""
import pathlib
import yaml


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_multi_constructor("!", lambda loader, suffix, node: None)   # ignore !Ref, !Sub, !GetAtt
T = yaml.load((pathlib.Path(__file__).parents[2] / "infra/template.yaml").read_text(encoding="utf-8"), Loader=_Loader)
FNS = {k: v["Properties"] for k, v in T["Resources"].items() if v["Type"] == "AWS::Serverless::Function"}


def _actions(props):
    out = set()
    for pol in props.get("Policies", []):
        for st in (pol.get("Statement") or []) if isinstance(pol, dict) else []:
            acts = st.get("Action")
            out.update(acts if isinstance(acts, list) else [acts])
    return out


def test_every_function_that_starts_follow_ups_can_do_so():
    # webhook (red/SOS/walk), web demo, and the nudge function's missed check-in guard
    for name in ("WebhookFn", "WebFn", "NudgeFn"):
        props = FNS[name]
        assert "STATE_MACHINE_ARN" in props.get("Environment", {}).get("Variables", {}), name
        assert "states:StartExecution" in _actions(props), name


ALARMS = {k: v["Properties"] for k, v in T["Resources"].items() if v["Type"] == "AWS::CloudWatch::Alarm"}


def test_alarms_watch_every_function_and_always_notify():
    assert set(ALARMS) == {"FailedRunAlarm", "ErrorAlarm", "ThrottleAlarm", "NoReminderAlarm"}
    ids = {name[:-2].lower() for name in FNS}
    for name in ("ErrorAlarm", "ThrottleAlarm"):       # a new function must be added to both
        watched = {m["Id"] for m in ALARMS[name]["Metrics"]} - {"total", "caught"}
        assert watched == ids, name
        assert all(f"FILL({i},0)" in ALARMS[name]["Metrics"][0]["Expression"] for i in ids)
    assert all(len(a["AlarmActions"]) == 1 for a in ALARMS.values())
    assert ALARMS["NoReminderAlarm"]["TreatMissingData"] == "breaching"     # no runs = no data, not zero


def test_caught_errors_are_really_logged_under_the_names_the_alarm_reads():
    src = (pathlib.Path(__file__).parents[2] / "backend/dhoop/handlers.py").read_text(encoding="utf-8")
    for res, event in (("WebhookErrorsCaught", "update_error"), ("WebErrorsCaught", "web_error")):
        assert event in T["Resources"][res]["Properties"]["FilterPattern"] and f'pipeline.log("{event}"' in src
