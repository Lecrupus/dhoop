"""Hindi words for numbers and clock times, so Polly says them the way people speak.

Polly reads "160/100" as "one sixty slash one hundred". People in Bihar say
"upar wala 160, neeche wala 100", and "saadhe saat baje", not "7:30".
"""

_UNITS = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस",
          "ग्यारह", "बारह"]


def hour_word(hour24: int) -> str:
    """12-hour clock word for an hour (0-23), e.g. 8 -> 'आठ', 13 -> 'एक'."""
    h = hour24 % 12
    return _UNITS[12 if h == 0 else h]


def part_of_day(hour24: int) -> str:
    if 4 <= hour24 < 12:
        return "सुबह"
    if 12 <= hour24 < 16:
        return "दोपहर"
    if 16 <= hour24 < 19:
        return "शाम"
    return "रात"


def clock_phrase(hour24: int, minute: int = 0) -> str:
    """Spoken time, e.g. (8, 0) -> 'सुबह आठ बजे', (7, 30) -> 'सुबह साढ़े सात बजे'."""
    pod = part_of_day(hour24)
    if minute == 0:
        return f"{pod} {hour_word(hour24)} बजे"
    if minute == 30:
        if hour24 % 12 == 1:
            return f"{pod} डेढ़ बजे"
        if hour24 % 12 == 2:
            return f"{pod} ढाई बजे"
        return f"{pod} साढ़े {hour_word(hour24)} बजे"
    if minute == 15:
        return f"{pod} सवा {hour_word(hour24)} बजे"
    if minute == 45:
        nxt = (hour24 + 1) % 24
        return f"{part_of_day(nxt)} पौने {hour_word(nxt)} बजे"
    return f"{pod} {hour_word(hour24)} बजकर {minute} मिनट"


def clock_digits(hour24: int, minute: int = 0) -> str:
    """Written time for the card, e.g. '8:00 बजे'."""
    h = hour24 % 12 or 12
    return f"{h}:{minute:02d} बजे"
