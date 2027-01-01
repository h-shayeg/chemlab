"""Gregorian to Persian (Jalali) dates, so a report shows what the app shows."""

from datetime import date

_MONTH_STARTS = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
_MONTHS = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)
_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def to_jalali(value: date) -> tuple[int, int, int]:
    """Correct for the years 1800 to 2200."""
    year, month, day = value.year, value.month, value.day
    leap_year = year + 1 if month > 2 else year
    days = (
        355666
        + 365 * year
        + (leap_year + 3) // 4
        - (leap_year + 99) // 100
        + (leap_year + 399) // 400
        + day
        + _MONTH_STARTS[month - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def persian_number(value: int) -> str:
    return str(value).translate(_DIGITS)


def persian_date(value: date) -> str:
    year, month, day = to_jalali(value)
    return f"{persian_number(day)} {_MONTHS[month - 1]} {persian_number(year)}"
