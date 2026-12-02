"""Paste to draft (OP1): read a pasted announcement ("Sort food at Riverside Pantry, Saturday 14 Dec, 10:00-13:00, 6 volunteers, 18+, bring closed shoes") and fill the posting form with what it finds. Plain rules, no AI and no paid service; the person checks and changes everything before posting."""

import re
from datetime import date, datetime, timedelta

from . import skills

MONTHS = {
    name: number
    for number, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        1,
    )
    for name in names
}
WEEKDAYS = {
    name: number
    for number, names in enumerate(
        [
            ("mon", "monday"),
            ("tue", "tues", "tuesday"),
            ("wed", "wednesday"),
            ("thu", "thur", "thurs", "thursday"),
            ("fri", "friday"),
            ("sat", "saturday"),
            ("sun", "sunday"),
        ]
    )
    for name in names
}
MONTH_NAMES = "|".join(sorted(MONTHS, key=len, reverse=True))
DAY_NAMES = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DAY_FIRST = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_NAMES})\b\.?(?:,?\s+(\d{{4}}))?", re.I
)
MONTH_FIRST = re.compile(
    rf"\b({MONTH_NAMES})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?", re.I
)
SLASH = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
TIME = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?"
RANGE = re.compile(rf"\b{TIME}\s*(?:-|–|\u2014|to|until)\s*{TIME}(?!\d)", re.I)
SPOTS = re.compile(
    r"\b(?:need(?:ed)?|up to|looking for|seeking|(?:we have )?room for)\s+(\d{1,3})\b|\b(\d{1,3})\s+(?:volunteers?|people|helpers?|spots?|places?)\b",
    re.I,
)
AGE = re.compile(
    r"\b(\d{2})\s*\+|\bages?\s+(\d{2})\s*(?:and|or)\s*(?:up|over|older)|\b(?:at least|minimum age(?: of)?|over)\s+(\d{2})\b",
    re.I,
)
BRING = re.compile(r"\bbring\s+([^.;\n]+)", re.I)
EVERY = re.compile(rf"\bevery\s+({DAY_NAMES})\b|\bweekly\b", re.I)
STREET = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9.' -]{2,40}?\s(?:st|street|ave|avenue|rd|road|blvd|boulevard|dr|drive|ln|lane|way|ct|court|pl|place)\b\.?",
    re.I,
)
ONLINE = re.compile(r"\b(online|remote(?:ly)?|virtual|from home|over zoom|video call)\b", re.I)
ONGOING = re.compile(
    r"\b(ongoing|flexible hours|any time|anytime|whenever you can|no fixed (?:date|time))\b", re.I
)
SYNONYMS = {
    "driving": ("driver", "driving", "deliver"),
    "teaching": ("teach", "mentor"),
    "tutoring": ("tutor", "homework"),
    "food": ("cook", "serve meals", "kitchen"),
    "cooking-large": ("cook for", "large meals"),
    "first-aid": ("first aid", "first-aid", "cpr"),
    "photography": ("photo", "video"),
    "translation": ("translat", "interpret", "bilingual"),
    "gardening": ("garden", "plant"),
    "animal-care": ("animal", "dog", "cat ", "kennel"),
    "elder-care": ("older adult", "senior", "elderly"),
    "childcare": ("children", "kids", "childcare"),
    "writing": ("writ", "edit"),
    "social-media": ("social media",),
    "lifting": ("lift", "carry", "heavy"),
    "painting": ("paint",),
    "carpentry": ("carpent", "woodwork"),
    "cleaning": ("clean",),
    "web-design": ("website", "web design", "graphic"),
    "data-entry": ("data entry", "spreadsheet"),
    "fundraising": ("fundrais", "donor"),
    "sports": ("coach", "sports"),
}


def _time(hour, minute, mark, other_mark=None):
    hour, minute = int(hour), int(minute or 0)
    mark = (mark or other_mark or "").lower().replace(".", "")
    if mark == "pm" and hour < 12:
        hour += 12
    if mark == "am" and hour == 12:
        hour = 0
    return (hour, minute) if hour < 24 and minute < 60 else None


def _date(text, today):
    """The first date in the text, or None. A date without a year is the next time it comes round."""
    found = ISO.search(text)
    if found:
        year, month, day = map(int, found.groups())
        return _safe(year, month, day)
    for pattern, order in ((DAY_FIRST, "dm"), (MONTH_FIRST, "md")):
        found = pattern.search(text)
        if found:
            parts = found.groups()
            day, month = (parts[0], parts[1]) if order == "dm" else (parts[1], parts[0])
            month = MONTHS[month.lower()]
            if parts[2]:
                return _safe(int(parts[2]), month, int(day))
            guess = _safe(today.year, month, int(day))
            if guess and guess < today:
                guess = _safe(today.year + 1, month, int(day))
            return guess
    found = SLASH.search(text)
    if found:
        first, second, year = map(int, found.groups())
        return _safe(year, first, second) if first <= 12 else _safe(year, second, first)
    found = re.search(rf"\b({DAY_NAMES})\b", text, re.I)
    if found:
        ahead = (WEEKDAYS[found.group(1).lower()] - today.weekday()) % 7 or 7
        return today + timedelta(days=ahead)
    if re.search(r"\btomorrow\b", text, re.I):
        return today + timedelta(days=1)
    return None


def _safe(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _skills(text):
    """Skill keys named in the text: by their label or by a few common words."""
    low = text.lower()
    found = []
    for key, label in skills.choices():
        words = [str(label).lower(), *SYNONYMS.get(key, ())]
        if any(word in low for word in words):
            found.append(key)
    return found[: skills.max_per_role()]


def read(text, today=None):
    """What the text says: ({day fields}, {role fields}, [what was found, in words for the page])."""
    today = today or date.today()
    text = (text or "").strip()[:4000]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    day, role, found = {}, {}, []
    if lines:
        day["title"] = re.split(r"[.!?]\s", lines[0])[0][:120]
        role["name"] = ""
        found.append("title")
        rest = " ".join(lines[1:]).strip()
        if rest:
            day["description"] = rest[:2000]
        elif len(lines[0]) > 120:
            day["description"] = text[:2000]
    when = _date(text, today)
    if ONGOING.search(text):
        day["kind"] = "ongoing"
        found.append("ongoing")
    elif when:
        times = RANGE.search(text)
        start = end = None
        if times:
            g = times.groups()
            start, end = _time(g[0], g[1], g[2], g[5]), _time(g[3], g[4], g[5], g[2])
        if start and end:
            found.append("times")
        else:
            start, end = (9, 0), (12, 0)
        day["starts_at"] = datetime(when.year, when.month, when.day, *start)
        day["ends_at"] = datetime(when.year, when.month, when.day, *end)
        found.append("date")
        every = EVERY.search(text)
        if every:
            day["repeat"] = "weekly"
            day["repeat_until"] = when + timedelta(weeks=12)
            found.append("repeat")
    if ONLINE.search(text):
        day["remote"] = True
        found.append("online")
    street = STREET.search(text)
    if street and not day.get("remote"):
        day["address"] = street.group(0).strip(" .")
        found.append("address")
    count = SPOTS.search(text)
    if count:
        role["spots"] = int(count.group(1) or count.group(2))
        found.append("spots")
    age = AGE.search(text)
    if age:
        role["min_age"] = int(next(g for g in age.groups() if g))
        found.append("age")
    bring = BRING.search(text)
    if bring:
        role["bring"] = bring.group(1).strip()[:200]
        found.append("bring")
    named = _skills(text)
    if named:
        role["skills_required"] = named
        found.append("skills")
    return day, role, found
