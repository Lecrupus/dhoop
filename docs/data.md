# Data sources

| Source | What | Licence | Refresh | When it's down |
|---|---|---|---|---|
| Open-Meteo forecast API (`api.open-meteo.com/v1/forecast`, `temperature_2m`, timezone Asia/Kolkata) | Today's hourly temperature at his city-level location | CC BY 4.0 | Fetched live at each check (4 s timeout) | No walk time is given ("मौसम की जानकारी नहीं मिली"); BP-only rules still apply |
| Open-Meteo geocoding API | City name → coordinates at sign-up, if he types a city instead of sharing location | CC BY 4.0 | On demand | He's asked to tap 📍 instead |
| His BP machine (photo) | Systolic, diastolic, pulse | His own data, with consent | Each morning | Typed numbers are accepted |
| Team BP photos (eval) | Accuracy test, Bedrock vs human-read truth | Team's own, no faces | Thu–Fri | n/a |
