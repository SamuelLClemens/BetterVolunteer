"""The Hebrew calendar's days of rest (slice CS4): the fixed arithmetic calendar (Dershowitz and Reingold, Calendrical Calculations) and from it the days on which work stops in Israel. Pure Python with no dependency: scripts/make_holidays.py writes data/countries/il/holidays.json from it, and a test keeps the file equal to what this makes."""

from datetime import date

EPOCH = -1373427  # the fixed day of 1 Tishri in year 1; day 1 is 1 January of year 1, so `date.toordinal` counts the same days
NISAN, IYAR, SIVAN, TISHRI = (
    1,
    2,
    3,
    7,
)  # Nisan is month 1 and Elul 6; Tishri 7 starts the year; Adar (II in a leap year) is 12 (13)
FRIDAY, SATURDAY, MONDAY = 4, 5, 0  # Python's weekday numbers


def leap(year):
    return (7 * year + 1) % 19 < 7


def _elapsed(year):
    """Days from the epoch to the day the year's first month begins, before the corrections of the calendar's four postponement rules."""
    months = (235 * year - 234) // 19
    days = 29 * months + (12084 + 13753 * months) // 25920
    return days + 1 if (3 * (days + 1)) % 7 < 3 else days


def new_year(year):
    """The fixed day of 1 Tishri of this Hebrew year."""
    first, second, third = _elapsed(year - 1), _elapsed(year), _elapsed(year + 1)
    fix = 2 if third - second == 356 else 1 if second - first == 382 else 0
    return EPOCH + second + fix


def year_length(year):
    return new_year(year + 1) - new_year(year)


def month_length(year, month):
    if month in (2, 4, 6, 10, 13):
        return 29
    if month == 12 and not leap(year):
        return 29
    if month == 8 and year_length(year) % 10 != 5:
        return 29
    if month == 9 and year_length(year) % 10 == 3:
        return 29
    return 30


def fixed(year, month, day):
    """The fixed day of a Hebrew date (month numbers count from Nisan, as above)."""
    last = 13 if leap(year) else 12
    total = new_year(year) + day - 1
    if month < TISHRI:
        total += sum(month_length(year, m) for m in range(TISHRI, last + 1))
        total += sum(month_length(year, m) for m in range(NISAN, month))
    else:
        total += sum(month_length(year, m) for m in range(TISHRI, month))
    return total


def gregorian(year, month, day):
    return date.fromordinal(fixed(year, month, day))


def _independence(year):
    """5 Iyar, moved the way Israeli law moves it: back to Thursday from a Friday or Saturday, on to Tuesday from a Monday."""
    day = gregorian(year, IYAR, 5)
    shift = {FRIDAY: -1, SATURDAY: -2, MONDAY: 1}.get(day.weekday(), 0)
    return date.fromordinal(day.toordinal() + shift)


def rest_days(first, last):
    """[(date, English name, Hebrew name)] of every day of rest from `first` to `last` inclusive (dates), in date order: the festival days when work stops by the Torah (Rosh Hashanah, Yom Kippur, Sukkot, Shemini Atzeret with Simchat Torah, the first and seventh days of Pesach, Shavuot) and Independence Day. Shabbat is weekly and is not listed."""
    found = []
    for year in range(first.year + 3760, last.year + 3762):
        found += [
            (gregorian(year, TISHRI, 1), "Rosh Hashanah", "ראש השנה"),
            (gregorian(year, TISHRI, 2), "Rosh Hashanah, second day", "ראש השנה, יום שני"),
            (gregorian(year, TISHRI, 10), "Yom Kippur", "יום כיפור"),
            (gregorian(year, TISHRI, 15), "Sukkot", "סוכות"),
            (
                gregorian(year, TISHRI, 22),
                "Shemini Atzeret and Simchat Torah",
                "שמיני עצרת ושמחת תורה",
            ),
            (gregorian(year, NISAN, 15), "Pesach", "פסח"),
            (gregorian(year, NISAN, 21), "Pesach, seventh day", "שביעי של פסח"),
            (_independence(year), "Independence Day", "יום העצמאות"),
            (gregorian(year, SIVAN, 6), "Shavuot", "שבועות"),
        ]
    return sorted(row for row in found if first <= row[0] <= last)
