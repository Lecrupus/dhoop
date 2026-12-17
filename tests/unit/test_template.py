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
