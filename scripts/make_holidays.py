"""Write data/countries/il/holidays.json, the days of rest in Israel, from the Hebrew calendar (apps/core/hebcal.py). Run it once a year to move the end of the list on: `uv run python scripts/make_holidays.py`; `--check` says whether the shipped file is what this would write (exit 1 if not), and a test does the same."""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from apps.core import hebcal  # noqa: E402

FILE = ROOT / "data" / "countries" / "il" / "holidays.json"
FIRST, LAST = date(2026, 1, 1), date(2031, 12, 31)
REST_FROM_HOUR = 16
ABOUT = (
    "The days when work stops in Israel (slice CS4), read by Find's 'Not on Shabbat or holidays' (apps/nearme/find) "
    "through apps/core/country.py. weekly_rest: Shabbat's weekday. rest_from_hour: from this hour (local time, 0 to 23) "
    "the evening before Shabbat or a day of rest counts as rest. A cautious fixed hour: candle-lighting is about 16:00 to "
    "16:30 on the shortest days and about 19:00 to 19:30 in June, depending on the city, so in summer an early Friday "
    "afternoon is left out although Shabbat has not begun; the founder may change the hour. days: made from the Hebrew "
    "calendar by scripts/make_holidays.py, never by hand: the festival days when work stops (Rosh Hashanah, Yom Kippur, "
    "Sukkot, Shemini Atzeret with Simchat Torah, the first and seventh days of Pesach, Shavuot) and Independence Day. "
    "Chol HaMoed, Hanukkah, Purim and the memorial days are not days of rest and are not listed. Each year run the script "
    "again to move `last` on; a test fails when the list ends within a year."
)


def render():
    """The file's text: one line per day, so a yearly change reads as added lines."""
    days = [
        json.dumps({"date": day.isoformat(), "en": en, "he": he}, ensure_ascii=False)
        for day, en, he in hebcal.rest_days(FIRST, LAST)
    ]
    head = [
        '  "_status": "DRAFT: founder to confirm",',
        f'  "_about": {json.dumps(ABOUT, ensure_ascii=False)},',
        '  "weekly_rest": "saturday",',
        f'  "rest_from_hour": {REST_FROM_HOUR},',
        f'  "first": "{FIRST.isoformat()}",',
        f'  "last": "{LAST.isoformat()}",',
        '  "days": [',
    ]
    body = ",\n".join(f"    {line}" for line in days)
    return "{\n" + "\n".join(head) + "\n" + body + "\n  ]\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    args = parser.parse_args()
    text = render()
    if args.check:
        same = FILE.is_file() and FILE.read_text(encoding="utf-8") == text
        print("holidays.json is up to date" if same else "holidays.json differs: run the script")
        return 0 if same else 1
    FILE.write_text(text, encoding="utf-8")
    print(f"wrote {FILE.relative_to(ROOT)}: {text.count(chr(10)) - 11} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
