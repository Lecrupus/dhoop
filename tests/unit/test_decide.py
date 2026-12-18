from datetime import datetime

import pytest

from dhoop.decide import (EMERGENCY, GREEN, RED, YELLOW, HourTemp, ImplausibleReading,
                          Reading, decide, first_warm_hour)
from dhoop import hindi

# Synthetic test data shaped like a cold Patna December morning: 7°C at 6 AM, 12°C by 9 AM, 21°C at 1 PM.
PATNA_COLD = [HourTemp(h, t) for h, t in [
    (5, 7.0), (6, 7.0), (7, 8.5), (8, 10.6), (9, 12.4), (10, 15.0), (11, 17.8),
    (12, 19.9), (13, 21.0), (14, 21.4), (15, 20.6), (16, 18.9), (17, 16.0)]]
# A cold-wave day that never warms up.
COLD_WAVE = [HourTemp(h, 6.0 + (h - 5) * 0.3) for h in range(0, 24)]
# A mild morning.
MILD = [HourTemp(h, 13.0 + h * 0.2) for h in range(0, 24)]
AT_6 = datetime(2026, 12, 18, 6, 0)


def test_symptom_beats_everything_even_normal_bp():
    d = decide(Reading(124, 80, 72), AT_6, MILD, symptoms=["chest_pain"])
    assert d.level == EMERGENCY and d.escalate_family and d.follow_up == "escalate_now"
    assert "112" in d.speech_hi


def test_unknown_symptom_codes_are_ignored():
    assert decide(Reading(124, 80, 72), AT_6, MILD, symptoms=["sneezing"]).level == GREEN


@pytest.mark.parametrize("s,d", [(180, 95), (150, 110), (210, 120)])
def test_severe_high_is_red_with_recheck(s, d):
    dec = decide(Reading(s, d, 80), AT_6, MILD)
    assert dec.level == RED and dec.rule == "R2_SEVERE_HIGH"
    assert dec.follow_up == "recheck_15m" and not dec.escalate_family


def test_severe_high_on_recheck_escalates_to_family():
    dec = decide(Reading(186, 104, 88), AT_6, MILD, is_recheck=True)
    assert dec.level == RED and dec.escalate_family and dec.follow_up == "escalate_now"


@pytest.mark.parametrize("s,d,p", [(88, 60, 70), (120, 80, 45), (120, 80, 130)])
def test_low_bp_or_bad_pulse_is_red(s, d, p):
    assert decide(Reading(s, d, p), AT_6, MILD).rule == "R3_LOW_OR_PULSE"


def test_pulse_missing_is_fine():
    assert decide(Reading(128, 82, None), AT_6, MILD).level == GREEN


def test_grade2_waits_for_first_hour_at_12c():
    dec = decide(Reading(164, 96, 78), AT_6, PATNA_COLD)
    assert dec.level == YELLOW and dec.rule == "R4_HIGH_OR_ABOVE_NORMAL"
    assert dec.walk_after_hour == 9 and dec.temp_at_walk_c == 12.4
    assert "सुबह नौ बजे के बाद" in dec.speech_hi
    assert dec.follow_up == "ask_waited"


def test_above_own_normal_counts_as_high():
    # 150 is below 160, but he usually runs at 122: that's 28 above.
    dec = decide(Reading(150, 88, 76), AT_6, PATNA_COLD, own_normal_systolic=122)
    assert dec.rule == "R4_HIGH_OR_ABOVE_NORMAL" and dec.walk_after_hour == 9


def test_not_above_own_normal_when_close():
    dec = decide(Reading(140, 88, 76), AT_6, MILD, own_normal_systolic=130)
    assert dec.level == GREEN


def test_grade2_on_cold_wave_day_means_no_outdoor_walk():
    dec = decide(Reading(166, 98, 80), AT_6, COLD_WAVE)
    assert dec.level == YELLOW and dec.walk_after_hour is None
    assert "घर के अंदर" in dec.speech_hi


def test_normal_bp_cold_morning_waits_for_sun():
    dec = decide(Reading(132, 84, 74), AT_6, PATNA_COLD)
    assert dec.level == YELLOW and dec.rule == "R5_COLD_NOW"
    assert dec.walk_after_hour == 9 and dec.temp_now_c == 7.0
    assert "धूप आने दीजिए" in dec.speech_hi


def test_between_10_and_12_with_normal_bp_is_green():
    at_8 = datetime(2026, 12, 18, 8, 0)
    assert decide(Reading(132, 84, 74), at_8, PATNA_COLD).level == GREEN


def test_normal_bp_mild_morning_is_green():
    dec = decide(Reading(126, 80, 70), AT_6, MILD)
    assert dec.level == GREEN and dec.walk_after_hour == 6
    assert "डॉक्टर" not in dec.speech_hi  # no medical claims in the walk message


def test_no_forecast_never_invents_a_time():
    dec = decide(Reading(126, 80, 70), AT_6, None)
    assert dec.level == YELLOW and dec.walk_after_hour is None
    assert dec.rule.endswith("NO_WEATHER")


def test_no_forecast_still_reds_on_severe_bp():
    assert decide(Reading(190, 112, 90), AT_6, None).level == RED


def test_no_walk_suggested_after_4pm():
    late = [HourTemp(h, 5.0 if h < 16 else 14.0) for h in range(24)]
    assert first_warm_hour(late, 6) is None


@pytest.mark.parametrize("r", [Reading(80, 120, 70), Reading(300, 90, 70),
                               Reading(120, 20, 70), Reading(120, 80, 250), Reading(120, 120, 70)])
def test_implausible_readings_are_rejected_not_guessed(r):
    with pytest.raises(ImplausibleReading):
        decide(r, AT_6, MILD)


def test_rules_checked_are_in_order():
    dec = decide(Reading(126, 80, 70), AT_6, MILD)
    assert dec.rules_checked == ["R1_SYMPTOMS", "R2_SEVERE_HIGH", "R3_LOW_OR_PULSE",
                                 "R4_HIGH_OR_ABOVE_NORMAL", "R5_COLD_NOW", "R6_WALK_NOW"]


def test_never_mentions_medicine():
    for r in [Reading(126, 80, 70), Reading(164, 96, 78), Reading(186, 104, 88)]:
        for f in [MILD, PATNA_COLD, COLD_WAVE]:
            text = decide(r, AT_6, f).speech_hi + decide(r, AT_6, f, is_recheck=True).speech_hi
            assert "दवा" not in text and "दवाई" not in text


@pytest.mark.parametrize("h,m,expected", [
    (6, 0, "सुबह छह बजे"), (7, 30, "सुबह साढ़े सात बजे"), (13, 0, "दोपहर एक बजे"),
    (13, 30, "दोपहर डेढ़ बजे"), (8, 45, "सुबह पौने नौ बजे"), (12, 0, "दोपहर बारह बजे")])
def test_hindi_clock(h, m, expected):
    assert hindi.clock_phrase(h, m) == expected


def test_high_reading_when_already_warm_does_not_say_wait_for_the_sun():
    warm_day = [HourTemp(h, 19.0) for h in range(5, 17)]
    dec = decide(Reading(164, 96, 78), datetime(2026, 12, 17, 11, 29), warm_day)
    assert dec.level == YELLOW and dec.walk_after_hour == 11
    assert "धूप आने दीजिए" not in dec.title_hi + dec.speech_hi and "धीरे" in dec.title_hi


# --- 17 Dec medical review (docs/user-research.md) ----------------------------

def test_dizziness_alone_means_sit_down_and_family_not_112():
    d = decide(Reading(124, 80, 72), AT_6, MILD, symptoms=["dizzy"])
    assert d.level == RED and d.rule == "R1B_STOP_WALK"
    assert d.escalate_family and d.follow_up == "escalate_now"
    assert d.title_hi == "बैठ जाइए, आज वॉक नहीं" and "112 पर कॉल" in d.speech_hi   # 112 only if worse


@pytest.mark.parametrize("extra", ["chest_pain", "cold_sweat", "nausea"])
def test_dizziness_with_a_red_flag_is_112(extra):
    d = decide(Reading(124, 80, 72), AT_6, MILD, symptoms=["dizzy", extra])
    assert d.level == EMERGENCY and d.title_hi == "अभी 112 पर कॉल कीजिए"


@pytest.mark.parametrize("code", ["fever", "irregular_beat"])
def test_fever_or_irregular_beat_icon_stops_the_walk(code):
    assert decide(Reading(124, 80, 72), AT_6, MILD, symptoms=[code]).rule == "R1B_STOP_WALK"


@pytest.mark.parametrize("p,rule", [(100, "R6_WALK_NOW"), (101, "R4_HIGH_OR_ABOVE_NORMAL"),
                                    (120, "R4_HIGH_OR_ABOVE_NORMAL"), (121, "R3_LOW_OR_PULSE")])
def test_fast_resting_pulse_is_yellow(p, rule):
    d = decide(Reading(124, 80, p), AT_6, MILD)
    assert d.rule == rule
    if rule.startswith("R4"):
        assert d.level == YELLOW and f"धड़कन {p}" in d.card_hi


def test_yellow_walk_only_if_completely_fine():
    d = decide(Reading(164, 96, 78), AT_6, PATNA_COLD)
    assert d.level == YELLOW and "पूरी तरह ठीक लगे तभी" in d.card_hi and "वॉक छोड़" in d.speech_hi


def test_green_still_says_dont_go_if_unwell():
    d = decide(Reading(124, 80, 72), AT_6, MILD)
    assert d.level == GREEN and "तबीयत ठीक न लगे" in d.card_hi and "🆘" in d.card_hi


def test_card_shows_the_same_decimal_as_the_chart_but_speech_says_whole_degrees():
    d = decide(Reading(164, 96, 78), AT_6, PATNA_COLD)          # first hour >= 12 °C is 9:00, 12.4 °C
    assert d.level == YELLOW and "(12.4°)" in d.card_hi
    assert "12 डिग्री" in d.speech_hi and "12.4" not in d.speech_hi


def test_no_walk_now_after_the_last_walk_hour_even_when_bp_and_weather_are_fine():
    evening = datetime(2026, 12, 18, 18, 0)
    d = decide(Reading(124, 80, 72), evening, MILD)
    assert d.level == YELLOW and d.rule == "R6_TOO_LATE" and d.walk_after_hour is None
    assert "घर के अंदर" in d.card_hi


def test_afternoon_before_the_last_walk_hour_can_still_be_green():
    d = decide(Reading(124, 80, 72), datetime(2026, 12, 18, 15, 0), MILD)
    assert d.level == GREEN and d.rule == "R6_WALK_NOW"


NIGHT_WARM = [HourTemp(h, t) for h, t in [(0, 12.4), (1, 12.2), (2, 12.0), (3, 11.8), (4, 11.3), (5, 10.9),
                                          (6, 10.4), (7, 11.7), (8, 13.9), (9, 15.8), (10, 17.3)]]


@pytest.mark.parametrize("bp", [Reading(124, 80, 72), Reading(147, 106, 92)])
def test_never_walk_now_at_night_even_if_the_night_is_mild(bp):
    d = decide(bp, datetime(2026, 12, 18, 0, 10), NIGHT_WARM)    # 12.4 °C at midnight
    assert d.level == YELLOW and d.walk_after_hour == 8, (d.rule, d.walk_after_hour)


@pytest.mark.parametrize("bp,near", [((159, 99), True), ((150, 80), True), ((140, 95), True), ((149, 94), False), ((132, 84), False)])
def test_green_says_so_when_the_bp_is_close_to_the_limit(bp, near):
    d = decide(Reading(*bp, 72), AT_6, MILD)
    assert d.level == "green" and ("160/100 की सीमा के पास" in d.card_hi) == near and ("Close to" in d.detail_en) == near


@pytest.mark.parametrize("limit,bp,level", [
    (None, (145, 85), "green"), ((150, 95), (145, 85), "green"), ((140, 90), (145, 85), "yellow"), ((140, 90), (130, 90), "yellow"),
    ((150, 95), (150, 80), "yellow"), ((140, 90), (182, 90), "red"),
    ((200, 120), (165, 85), "yellow"), (("x",), (165, 85), "yellow"), ([], (165, 85), "yellow")])   # never above 160/100
def test_his_own_limit_can_only_be_lower(limit, bp, level):
    assert decide(Reading(*bp, 72), AT_6, MILD, limit=limit).level == level


def test_his_own_limit_is_named():
    d = decide(Reading(145, 85, 72), AT_6, MILD, limit=(140, 90))
    assert "आपके लिए तय सीमा" in d.card_hi and "140/90" in d.detail_en
    assert "140/90 की सीमा के पास" in decide(Reading(132, 84, 72), AT_6, MILD, limit=(140, 90)).card_hi
