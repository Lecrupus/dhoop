"""Today's hourly temperature from Open-Meteo (free, no key, CC BY 4.0).

Returns None when the forecast can't be fetched; the decision engine then
refuses to give a walk time rather than guess.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Optional

from .decide import HourTemp

URL = "https://api.open-meteo.com/v1/forecast"
SOURCE = "Open-Meteo.com (CC BY 4.0)"


def parse_hourly(payload: dict, day: str) -> list[HourTemp]:
    """Pick the hours of `day` (YYYY-MM-DD, local) out of an Open-Meteo hourly payload."""
    hourly = payload.get("hourly") or {}
    out = []
    for ts, temp in zip(hourly.get("time", []), hourly.get("temperature_2m", [])):
        if temp is None or not ts.startswith(day):
            continue
        out.append(HourTemp(int(ts[11:13]), float(temp)))
    return out


def fetch_today(lat: float, lon: float, now: datetime, timeout: float = 4.0) -> Optional[list[HourTemp]]:
    q = urllib.parse.urlencode({"latitude": f"{lat:.2f}", "longitude": f"{lon:.2f}",
                                "hourly": "temperature_2m", "timezone": "Asia/Kolkata",
                                "forecast_days": 2})
    try:
        with urllib.request.urlopen(f"{URL}?{q}", timeout=timeout) as r:
            payload = json.loads(r.read())
    except Exception:
        return None
    hours = parse_hourly(payload, now.strftime("%Y-%m-%d"))
    return hours if len(hours) >= 12 else None


def geocode(name: str, timeout: float = 4.0) -> Optional[dict]:
    """City name -> {name, lat, lon, admin1}. India only. None if not found."""
    q = urllib.parse.urlencode({"name": name, "count": 1, "language": "hi", "countryCode": "IN"})
    try:
        with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{q}", timeout=timeout) as r:
            res = (json.loads(r.read()).get("results") or [None])[0]
    except Exception:
        return None
    if not res:
        return None
    return {"name": res.get("name"), "lat": round(res["latitude"], 2), "lon": round(res["longitude"], 2),
            "admin1": res.get("admin1")}
