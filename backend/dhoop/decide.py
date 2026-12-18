"""Dhoop's decision engine. Pure code: no AWS, no network, no AI.

AI reads the BP machine. This module decides what to tell the person.
Every rule has an id that is logged with each decision and shown in the app
("Dhoop ka niyam"). Thresholds are starting values; sources are in docs/rules.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Sequence

from . import hindi

# --- thresholds (docs/rules.md explains each) --------------------------------
SEVERE_SYS = 180          # ≥ 180 systolic: severe, no walk
SEVERE_DIA = 110          # ≥ 110 diastolic: severe, no walk
HIGH_SYS = 160            # 160–179: grade 2, walk only in warmth
HIGH_DIA = 100            # 100–109: grade 2, walk only in warmth
LOW_SYS = 90              # < 90 systolic: too low
PULSE_LOW = 50            # pulse < 50
PULSE_HIGH = 120          # pulse > 120
PULSE_FAST = 100          # resting pulse > 100: yellow (medical reviewer, 17 Dec)
ABOVE_OWN_NORMAL = 25     # systolic this far above his own normal
# His doctor may want a lower line than 160/100 (heart disease, diabetes, an old stroke). It can
# only go down: nobody can set a limit that lets a walk through at 160/100 or above.
LIMITS = ((HIGH_SYS, HIGH_DIA), (150, 95), (140, 90))
NEAR_BY = (10, 5)         # still green, but within this of his limit: say so
COLD_NOW_C = 10.0         # below this now: wait for the sun
WARM_ENOUGH_C = 12.0      # first hour at or above this is the walk window
LAST_WALK_HOUR = 16       # don't suggest a walk at or after 16:00
FIRST_WALK_HOUR = 5       # ...or before 05:00: at night the walk is suggested for the morning

# Plausible ranges for a home BP machine. Outside them, the reading is rejected.
PLAUSIBLE = {"systolic": (60, 260), "diastolic": (30, 160), "pulse": (30, 200)}

# Call 112 now. Reviewed 17 Dec by a medical student (docs/user-research.md): added cold sweat
# and nausea; dizziness alone moved to STOP_WALK.
CALL_112 = {
    "chest_pain": "सीने में दर्द या दबाव",
    "breathless": "साँस फूलना",
    "one_side_weak": "एक तरफ़ कमज़ोरी या सुन्नपन",
    "slurred_speech": "बोलने में दिक्कत",
    "severe_headache": "अचानक तेज़ सिरदर्द",
    "vision_loss": "अचानक धुंधला दिखना",
    "confusion": "उलझन या बेहोशी जैसा",
    "fainting": "बेहोश होना",
    "cold_sweat": "अचानक ठंडा पसीना",
    "nausea": "अचानक जी मिचलाना या उल्टी",
}
# No walk today: sit down, and the family is told. Not 112 on its own; 112 if a CALL_112
# symptom comes with it.
STOP_WALK = {
    "dizzy": "चक्कर या संतुलन बिगड़ना",
    "fever": "बुखार",
    "irregular_beat": "BP मशीन पर अनियमित धड़कन का निशान",
}
SYMPTOMS = {**CALL_112, **STOP_WALK}
SYMPTOMS_EN = {
    "chest_pain": "chest pain or pressure", "breathless": "breathlessness", "one_side_weak": "weakness on one side",
    "slurred_speech": "slurred speech", "severe_headache": "sudden severe headache", "vision_loss": "sudden vision loss",
    "confusion": "confusion", "fainting": "fainting", "cold_sweat": "sudden cold sweat", "nausea": "sudden nausea or vomiting",
    "dizzy": "dizziness", "fever": "fever", "irregular_beat": "the machine's irregular-heartbeat icon",
}

GREEN, YELLOW, RED, EMERGENCY = "green", "yellow", "red", "emergency"
DISCLAIMER_HI = "धूप डॉक्टर नहीं है।"


@dataclass(frozen=True)
class Reading:
    systolic: int
    diastolic: int
    pulse: Optional[int] = None


@dataclass(frozen=True)
class HourTemp:
    hour: int        # local hour 0–23, today
    temp_c: float


@dataclass
class Decision:
    level: str                      # green | yellow | red | emergency
    rule: str                       # rule id, e.g. "R2_SEVERE_HIGH"
    title_hi: str                   # short card title
    speech_hi: str                  # what Polly says
    card_hi: str                    # what the card says
    title_en: str
    detail_en: str
    walk_after_hour: Optional[int] = None
    temp_now_c: Optional[float] = None
    temp_at_walk_c: Optional[float] = None
    follow_up: Optional[str] = None  # recheck_15m | escalate_now | ask_waited | None
    escalate_family: bool = False
    rules_checked: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class ImplausibleReading(ValueError):
    """The numbers can't be a real BP reading; ask for a new photo, never guess."""


def validate(reading: Reading) -> None:
    for name in ("systolic", "diastolic", "pulse"):
        value = getattr(reading, name)
        if value is None:
            if name == "pulse":
                continue
            raise ImplausibleReading(f"{name} missing")
        lo, hi = PLAUSIBLE[name]
        if not (lo <= value <= hi):
            raise ImplausibleReading(f"{name}={value} outside {lo}-{hi}")
    if reading.systolic <= reading.diastolic:
        raise ImplausibleReading("systolic must be above diastolic")


def safe_limit(limit: Optional[Sequence[int]]) -> tuple:
    """One of LIMITS. Anything else, such as a damaged profile, means the default."""
    try:
        pair = (int(limit[0]), int(limit[1]))
    except (TypeError, ValueError, IndexError, KeyError):
        return LIMITS[0]
    return pair if pair in LIMITS else LIMITS[0]


def _temp_at(forecast: Sequence[HourTemp], hour: int) -> Optional[float]:
    for h in forecast:
        if h.hour == hour:
            return h.temp_c
    return None


def first_warm_hour(forecast: Sequence[HourTemp], from_hour: int,
                    threshold: float = WARM_ENOUGH_C) -> Optional[HourTemp]:
    """First hour at or after from_hour (and before LAST_WALK_HOUR) at or above threshold."""
    for h in sorted(forecast, key=lambda x: x.hour):
        if from_hour <= h.hour < LAST_WALK_HOUR and h.temp_c >= threshold:
            return h
    return None


def _bp_speech(r: Reading) -> str:
    return f"आपका BP ऊपर का {r.systolic}, नीचे का {r.diastolic} है।"


def decide(reading: Reading,
           now: datetime,
           forecast: Optional[Sequence[HourTemp]],
           symptoms: Sequence[str] = (),
           own_normal_systolic: Optional[int] = None,
           is_recheck: bool = False,
           limit: Optional[Sequence[int]] = None) -> Decision:
    """Decide walk now / wait for warmth / rest / call 112.

    `now` is local time (IST). `forecast` is today's hourly temperature for his
    location, or None if the weather data is missing or stale.
    """
    validate(reading)
    high_sys, high_dia = safe_limit(limit)
    own_limit = (high_sys, high_dia) != LIMITS[0]
    checked: list[str] = []
    bp_text = f"{reading.systolic}/{reading.diastolic}"
    pulse_text = f", धड़कन {reading.pulse}" if reading.pulse else ""

    # R1: warning symptoms beat everything.
    checked.append("R1_SYMPTOMS")
    if any(x in SYMPTOMS for x in symptoms):
        return emergency(symptoms, checked)     # 112, or "sit down" for STOP_WALK alone

    # R2: severe high.
    checked.append("R2_SEVERE_HIGH")
    if reading.systolic >= SEVERE_SYS or reading.diastolic >= SEVERE_DIA:
        return _red(reading, "R2_SEVERE_HIGH", is_recheck, checked,
                    reason_hi="यह बहुत ज़्यादा है।",
                    reason_en=f"BP {bp_text} is at or above {SEVERE_SYS}/{SEVERE_DIA}.")

    # R3: too low, or pulse out of range.
    checked.append("R3_LOW_OR_PULSE")
    pulse_bad = reading.pulse is not None and (reading.pulse < PULSE_LOW or reading.pulse > PULSE_HIGH)
    pulse_fast = reading.pulse is not None and PULSE_FAST < reading.pulse <= PULSE_HIGH
    if reading.systolic < LOW_SYS or pulse_bad:
        return _red(reading, "R3_LOW_OR_PULSE", is_recheck, checked,
                    reason_hi=f"धड़कन {reading.pulse} है, यह सामान्य सीमा से बाहर है।" if pulse_bad
                    else "यह बहुत कम है।",
                    reason_en=(f"Pulse {reading.pulse} is outside {PULSE_LOW}-{PULSE_HIGH}." if pulse_bad
                               else f"Systolic {reading.systolic} is below {LOW_SYS}."))

    now_hour = now.hour
    temp_now = _temp_at(forecast, now_hour) if forecast else None

    # R4: high (grade 2), well above his own normal, or a fast resting pulse: walk only in warmth.
    checked.append("R4_HIGH_OR_ABOVE_NORMAL")
    above_normal = (own_normal_systolic is not None
                    and reading.systolic >= own_normal_systolic + ABOVE_OWN_NORMAL)
    high = reading.systolic >= high_sys or reading.diastolic >= high_dia
    if high or above_normal or pulse_fast:
        if high:
            why_hi, why_en = "यह ज़्यादा है।", f"BP {bp_text} is in the {HIGH_SYS}/{HIGH_DIA} band."
            if own_limit:
                why_hi = "यह आपके लिए तय सीमा पर या उससे ऊपर है।"
                why_en = f"BP {bp_text} is at or above his own limit, {high_sys}/{high_dia}."
        elif above_normal:
            why_hi = "यह आपके सामान्य BP से काफ़ी ज़्यादा है।"
            why_en = f"Systolic {reading.systolic} is {ABOVE_OWN_NORMAL}+ above his normal {own_normal_systolic}."
        else:
            why_hi = f"धड़कन {reading.pulse} है, आराम में यह तेज़ है।"
            why_en = f"Resting pulse {reading.pulse} is above {PULSE_FAST}."
        if forecast is None:
            return _weather_unknown(reading, "R4_HIGH_OR_ABOVE_NORMAL", checked, why_hi, why_en)
        warm = first_warm_hour(forecast, max(now_hour, FIRST_WALK_HOUR))
        if warm is None:
            return Decision(
                level=YELLOW, rule="R4_HIGH_OR_ABOVE_NORMAL",
                title_hi="आज बाहर वॉक नहीं",
                speech_hi=f"{_bp_speech(reading)} {why_hi} आज बाहर ठंड रहेगी, इसलिए बाहर वॉक मत कीजिए। घर के अंदर आराम से टहलिए।",
                card_hi=f"BP {bp_text}{pulse_text}। {why_hi} आज धूप में भी {WARM_ENOUGH_C:g}° तक गरमी नहीं होगी। घर के अंदर टहलिए।",
                title_en="No outdoor walk today",
                detail_en=f"{why_en} No hour today reaches {WARM_ENOUGH_C:g}°C before {LAST_WALK_HOUR}:00.",
                temp_now_c=temp_now, rules_checked=checked)
        return _wait_for(reading, "R4_HIGH_OR_ABOVE_NORMAL", warm, now_hour, temp_now, checked,
                         lead_hi=why_hi, lead_en=why_en)

    # R5: BP in range, but it's cold now: wait for the sun.
    checked.append("R5_COLD_NOW")
    if forecast is None:
        return _weather_unknown(reading, "R5_COLD_NOW", checked, "", "")
    night = now_hour < FIRST_WALK_HOUR
    if night or (temp_now is not None and temp_now < COLD_NOW_C):
        warm = first_warm_hour(forecast, max(now_hour + 1, FIRST_WALK_HOUR))
        if warm is None:
            return Decision(
                level=YELLOW, rule="R5_COLD_NOW",
                title_hi="आज बहुत ठंड है",
                speech_hi=f"{_bp_speech(reading)} अभी बाहर {_deg(temp_now)} डिग्री है, और आज ज़्यादा गरमी नहीं होगी। आज घर के अंदर ही टहलिए।",
                card_hi=f"BP {bp_text}{pulse_text}। अभी {_deg1(temp_now)}°। आज {WARM_ENOUGH_C:g}° तक नहीं पहुँचेगा। घर के अंदर टहलिए।",
                title_en="Too cold all day",
                detail_en=f"Now {temp_now:.1f}°C; no hour reaches {WARM_ENOUGH_C:g}°C before {LAST_WALK_HOUR}:00.",
                temp_now_c=temp_now, rules_checked=checked)
        if night:
            return _wait_for(reading, "R5_COLD_NOW", warm, now_hour, temp_now, checked,
                             lead_hi="अभी रात है, सुबह होने दीजिए।",
                             lead_en=f"It is {now_hour:02d}:00, before the {FIRST_WALK_HOUR:02d}:00 morning window.")
        return _wait_for(reading, "R5_COLD_NOW", warm, now_hour, temp_now, checked,
                         lead_hi=f"अभी बाहर {_deg(temp_now)} डिग्री है, बहुत ठंड है।",
                         lead_en=f"Now {temp_now:.1f}°C, below {COLD_NOW_C:g}°C.")

    # R6: walk now, but only inside the morning-to-afternoon window every other rule uses.
    checked.append("R6_WALK_NOW")
    if now_hour >= LAST_WALK_HOUR:
        return Decision(
            level=YELLOW, rule="R6_TOO_LATE",
            title_hi="आज की वॉक का समय निकल गया",
            speech_hi=f"{_bp_speech(reading)} अब शाम है, बाहर ठंड बढ़ेगी। आज बाहर वॉक मत कीजिए, घर के अंदर टहलिए। कल सुबह फिर BP की फ़ोटो भेजिए।",
            card_hi=f"BP {bp_text}{pulse_text}। अब शाम है, बाहर ठंड बढ़ेगी। आज घर के अंदर टहलिए; कल सुबह फिर देखेंगे।",
            title_en="Too late for an outdoor walk today",
            detail_en=f"BP {bp_text} is in range, but it is after {LAST_WALK_HOUR}:00, when Dhoop never suggests an outdoor walk.",
            temp_now_c=temp_now, rules_checked=checked)
    temp_words = f" अभी बाहर {_deg(temp_now)} डिग्री है।" if temp_now is not None else ""
    near = reading.systolic >= high_sys - NEAR_BY[0] or reading.diastolic >= high_dia - NEAR_BY[1]
    near_hi = f" BP {high_sys}/{high_dia} की सीमा के पास है, इसलिए आज धीरे चलिए।" if near else ""
    near_say = " BP ज़्यादा वाली सीमा के पास है, इसलिए आज धीरे चलिए।" if near else ""
    near_en = f" Close to the {high_sys}/{high_dia} limit, so walk gently." if near else ""
    return Decision(
        level=GREEN, rule="R6_WALK_NOW",
        title_hi="अभी वॉक पर जा सकते हैं",
        speech_hi=f"{_bp_speech(reading)}{near_say}{temp_words} आप अभी वॉक पर जा सकते हैं। टोपी, मफ़लर और गरम कपड़े पहनकर जाइए। तबीयत ठीक न लगे, तो मत जाइए।",
        card_hi=f"BP {bp_text}{pulse_text}।{near_hi}{temp_words} टोपी, मफ़लर, गरम कपड़े पहनकर जाइए। {UNWELL_HI}",
        title_en="OK to walk now",
        detail_en=f"BP {bp_text} below {high_sys}/{high_dia}; now {temp_now if temp_now is not None else '?'}°C ≥ {COLD_NOW_C:g}°C.{near_en}",
        walk_after_hour=now_hour, temp_now_c=temp_now, temp_at_walk_c=temp_now,
        rules_checked=checked)


# --- helpers -----------------------------------------------------------------

UNWELL_HI = "तबीयत ठीक न लगे तो मत जाइए, 🆘 दबाइए।"
UNWELL_WEB_HI = "तबीयत ठीक न लगे तो मत जाइए, घर में किसी को बताइए।"
FEEL_FINE_HI = "पूरी तरह ठीक लगे तभी जाइए, वरना आज वॉक छोड़ दीजिए।"


def emergency(symptoms: Sequence[str], checked: Optional[list] = None) -> Decision:
    """R1 on its own: a warning symptom needs no BP reading to act on.

    A CALL_112 symptom means call 112 and alert family. A STOP_WALK symptom alone (dizziness,
    fever, the machine's irregular-beat icon) means sit down, no walk, family told: not 112."""
    named = [SYMPTOMS[s] for s in symptoms if s in SYMPTOMS]
    known = [SYMPTOMS_EN[s] for s in symptoms if s in SYMPTOMS]
    if not any(s in CALL_112 for s in symptoms):
        return Decision(
            level=RED, rule="R1B_STOP_WALK",
            title_hi="बैठ जाइए, आज वॉक नहीं",
            speech_hi=("अभी बैठ जाइए, आज वॉक पर मत जाइए। मैं आपके परिवार को बता रही हूँ। "
                       "अगर सीने में दर्द, साँस फूलना, ठंडा पसीना या उल्टी हो, तो अभी 112 पर कॉल कीजिए।"),
            card_hi=f"तकलीफ़: {', '.join(named)}। बैठ जाइए, आज वॉक नहीं। परिवार को बताया जा रहा है। "
                    "सीने में दर्द, साँस फूलना, ठंडा पसीना या उल्टी हो तो 112।",
            title_en="Sit down, no walk today",
            detail_en=f"Reported: {', '.join(known)}. Not a 112 sign on its own. Family alerted.",
            follow_up="escalate_now", escalate_family=True, rules_checked=checked or ["R1_SYMPTOMS"])
    return Decision(
        level=EMERGENCY, rule="R1_SYMPTOMS",
        title_hi="अभी 112 पर कॉल कीजिए",
        speech_hi="अभी 112 पर कॉल कीजिए। वॉक पर मत जाइए। मैं आपके परिवार को भी बता रही हूँ।",
        card_hi=f"तकलीफ़: {', '.join(named)}। अभी 112 पर कॉल कीजिए। परिवार को बताया जा रहा है।",
        title_en="Call 112 now",
        detail_en=f"Reported: {', '.join(known)}. Family alerted at once.",
        follow_up="escalate_now", escalate_family=True, rules_checked=checked or ["R1_SYMPTOMS"])


def _deg(t: Optional[float]) -> str:
    return "?" if t is None else str(round(t))


def _deg1(t) -> str:
    """Written cards: one decimal, the same figure the chart and the postmark show. Speech keeps whole degrees."""
    return "?" if t is None else f"{t:.1f}"


def _red(reading: Reading, rule: str, is_recheck: bool, checked: list,
         reason_hi: str, reason_en: str) -> Decision:
    bp_text = f"{reading.systolic}/{reading.diastolic}"
    if is_recheck:
        return Decision(
            level=RED, rule=rule,
            title_hi="दोबारा भी BP सीमा से बाहर",
            speech_hi=f"{_bp_speech(reading)} दोबारा नापने पर भी {reason_hi} आज वॉक पर मत जाइए। मैं आपके परिवार को बता रही हूँ। अगर सीने में दर्द, साँस फूलना या चक्कर हो, तो अभी 112 पर कॉल कीजिए।",
            card_hi=f"दूसरी बार भी BP {bp_text}। {reason_hi} परिवार को बताया जा रहा है। तकलीफ़ हो तो 112।",
            title_en="Still out of range on re-check",
            detail_en=f"{reason_en} Second reading: family escalation starts.",
            follow_up="escalate_now", escalate_family=True, rules_checked=checked)
    return Decision(
        level=RED, rule=rule,
        title_hi="आज वॉक नहीं, आराम कीजिए",
        speech_hi=f"{_bp_speech(reading)} {reason_hi} आज वॉक पर मत जाइए। बैठ जाइए, पंद्रह मिनट आराम कीजिए, फिर दोबारा BP नापकर फ़ोटो भेजिए।",
        card_hi=f"BP {bp_text}। {reason_hi} बैठिए, 15 मिनट आराम, फिर दोबारा नापकर फ़ोटो भेजिए।",
        title_en="No walk: rest 15 min, re-measure",
        detail_en=f"{reason_en} Re-check in 15 min; still out of range or no reply in 20 min → family.",
        follow_up="recheck_15m", rules_checked=checked)


def _wait_for(reading: Reading, rule: str, warm: HourTemp, now_hour: int,
              temp_now: Optional[float], checked: list, lead_hi: str, lead_en: str) -> Decision:
    bp_text = f"{reading.systolic}/{reading.diastolic}"
    if warm.hour <= now_hour:      # already warm enough: no waiting, but a gentler walk
        return Decision(
            level=YELLOW, rule=rule,
            title_hi="धूप है: धीरे और कम देर चलिए",
            speech_hi=(f"{_bp_speech(reading)} {lead_hi} अभी धूप है, {_deg(warm.temp_c)} डिग्री। "
                       f"वॉक पर जा सकते हैं, पर आज धीरे और कम देर चलिए। गरम कपड़े पहनकर जाइए। {FEEL_FINE_HI}"),
            card_hi=f"BP {bp_text}। {lead_hi} अभी धूप है ({_deg1(warm.temp_c)}°): वॉक अभी, धीरे और कम देर। {FEEL_FINE_HI}",
            title_en="Warm now: walk, but gently and shorter",
            detail_en=f"{lead_en} It is already ≥ {WARM_ENOUGH_C:g}°C ({warm.temp_c:.1f}°C), so no wait.",
            walk_after_hour=warm.hour, temp_now_c=temp_now, temp_at_walk_c=warm.temp_c,
            follow_up=None, rules_checked=checked)
    when_hi = hindi.clock_phrase(warm.hour) + " के बाद"
    when_card = hindi.clock_digits(warm.hour) + " के बाद"
    return Decision(
        level=YELLOW, rule=rule,
        title_hi="धूप आने दीजिए",
        speech_hi=(f"{_bp_speech(reading)} {lead_hi} धूप आने दीजिए। {when_hi} वॉक पर जाइए, "
                   f"तब {_deg(warm.temp_c)} डिग्री होगा। गरम कपड़े पहनकर जाइए। {FEEL_FINE_HI}"),
        card_hi=f"BP {bp_text}। {lead_hi} वॉक: {when_card} ({_deg1(warm.temp_c)}°)। {FEEL_FINE_HI}",
        title_en=f"Wait for warmth: walk after {warm.hour:02d}:00",
        detail_en=f"{lead_en} First hour ≥ {WARM_ENOUGH_C:g}°C is {warm.hour:02d}:00 ({warm.temp_c:.1f}°C).",
        walk_after_hour=warm.hour, temp_now_c=temp_now, temp_at_walk_c=warm.temp_c,
        follow_up="ask_waited", rules_checked=checked)


def _weather_unknown(reading: Reading, rule: str, checked: list, why_hi: str, why_en: str) -> Decision:
    bp_text = f"{reading.systolic}/{reading.diastolic}"
    return Decision(
        level=YELLOW, rule=rule + "+NO_WEATHER",
        title_hi="मौसम की जानकारी नहीं मिली",
        speech_hi=f"{_bp_speech(reading)} {why_hi} अभी मौसम की जानकारी नहीं मिली, इसलिए समय नहीं बता सकती। धूप निकलने के बाद ही वॉक पर जाइए।".replace("  ", " "),
        card_hi=f"BP {bp_text}। {why_hi} मौसम का डेटा नहीं मिला: धूप निकलने के बाद ही जाइए।".replace("  ", " "),
        title_en="Weather data missing: not giving a time",
        detail_en=f"{why_en} Forecast unavailable or stale, so no walk time is given.".strip(),
        rules_checked=checked)
