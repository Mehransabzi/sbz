from datetime import date, timedelta


def jalali_start(year):
    breaks = (-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635,
              2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178)
    if not breaks[0] <= year < breaks[-1]:
        raise ValueError("Jalali year is outside the supported range")
    leap_days = -14
    previous = breaks[0]
    for boundary in breaks[1:]:
        jump = boundary - previous
        if year < boundary:
            break
        leap_days += (jump // 33) * 8 + (jump % 33) // 4
        previous = boundary
    elapsed = year - previous
    leap_days += (elapsed // 33) * 8 + ((elapsed % 33) + 3) // 4
    if jump % 33 == 4 and jump - elapsed == 4:
        leap_days += 1
    gregorian = year + 621
    gregorian_leaps = gregorian // 4 - ((gregorian // 100 + 1) * 3) // 4 - 150
    return date(gregorian, 3, 20 + leap_days - gregorian_leaps)


def jalali_parts(day):
    year = day.year - 621
    start = jalali_start(year)
    if day < start:
        year -= 1
        start = jalali_start(year)
    offset = (day - start).days
    if offset < 186:
        return year, offset // 31 + 1, offset % 31 + 1
    offset -= 186
    return year, offset // 30 + 7, offset % 30 + 1


def gregorian_date(year, month, day):
    if not 1 <= month <= 12 or not 1 <= day <= (31 if month <= 6 else 30):
        raise ValueError("Invalid Jalali date")
    offset = (month - 1) * 31 if month <= 6 else 186 + (month - 7) * 30
    result = jalali_start(year) + timedelta(days=offset + day - 1)
    if result >= jalali_start(year + 1):
        raise ValueError("Invalid Jalali date")
    return result


def month_bounds(year, month):
    return gregorian_date(year, month, 1), gregorian_date(
        year + (month == 12), month % 12 + 1, 1
    )
