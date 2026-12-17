from dhoop.weather import parse_hourly


def test_parse_hourly_keeps_only_today_and_skips_nulls():
    payload = {"hourly": {"time": ["2026-12-18T05:00", "2026-12-18T06:00", "2026-12-19T05:00"],
                          "temperature_2m": [7.1, None, 9.0]}}
    hours = parse_hourly(payload, "2026-12-18")
    assert [(h.hour, h.temp_c) for h in hours] == [(5, 7.1)]


def test_parse_hourly_empty_payload():
    assert parse_hourly({}, "2026-12-18") == []
