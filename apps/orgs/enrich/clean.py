"""Cleaning of every imported value before it is stored (R3): plain text only, length caps, a phone number, a public email, an https website. Anything that does not fit is dropped, never repaired into something else."""

import html
import re
from urllib.parse import urlsplit

TAGS = re.compile(r"<[^>]*>")
SPACE = re.compile(r"\s+")
PHONE = re.compile(r"^\+?[\d\s().-]{7,20}$")
EMAIL = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,80}\.[A-Za-z]{2,}$")
SKIP_MAILBOXES = (
    "noreply",
    "no-reply",
    "donotreply",
    "webmaster",
    "privacy",
    "abuse",
    "postmaster",
)


def _sentence_case(plain, names):
    """ALL CAPITALS (how IRS filings are typed) in sentence case; words that are in the organization's own name keep their capital."""
    proper = {w.lower() for w in names if len(w) > 2}
    out = re.sub(r"(^|[.!?:]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), plain.lower())
    return re.sub(
        r"[\w']+", lambda m: m.group(0).capitalize() if m.group(0) in proper else m.group(0), out
    )


def text(value, limit, names=()):
    """Plain one-paragraph text of at most `limit` characters (cut at a word), or ''. Tags and entities are removed; text typed in capitals only is written in sentence case, with the words of `names` (the organization's name) kept capitalised."""
    if not isinstance(value, str):
        return ""
    plain = SPACE.sub(" ", html.unescape(TAGS.sub(" ", value)).replace("~", ",")).strip()
    plain = "".join(c for c in plain if c.isprintable())
    letters = [c for c in plain if c.isalpha() and c.isascii()]
    if len(letters) >= 4 and not any(c.islower() for c in letters):
        plain = _sentence_case(plain, names)
    if len(plain) > limit:
        plain = plain[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return plain


# The goal every Israeli public-benefit company writes: no information about what it does.
EMPTY_MISSIONS = (
    "לעסוק בסוגי עיסוק שפורטו בתקנון",
    "לעסוק בסוגי עיסוק שפורטו במסמכי היסוד",
    "to engage in occupations listed in the articles",
)


def empty_mission(value):
    """True for a stock goal that says nothing about the organization (a short text that only names the occupations listed in its articles)."""
    plain = SPACE.sub(" ", value or "").strip().lower()
    return any(phrase in plain and len(plain) <= len(phrase) + 12 for phrase in EMPTY_MISSIONS)


def mission(value, limit, names=()):
    """`text` for a mission, or '' when it is a stock goal that tells a visitor nothing."""
    plain = text(value, limit, names)
    return "" if empty_mission(plain) else plain


def phone(value, country="US"):
    """A phone number as it is usually written, or ''. Ten digits in the United States become (202) 303-4498."""
    if not isinstance(value, str) or not PHONE.match(value.strip()):
        return ""
    digits = re.sub(r"\D", "", value)
    if not 7 <= len(digits) <= 15:
        return ""
    if country == "US" and len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    return value.strip()


def email(value):
    """A public contact address, or '' for anything else (no mailbox that is not for people)."""
    if not isinstance(value, str):
        return ""
    address = value.strip().lower()
    if not EMAIL.match(address) or address.split("@")[0] in SKIP_MAILBOXES:
        return ""
    return address


def website(value):
    """The https address of a site's front page, or ''. A bare `WWW.EXAMPLE.ORG` or an http address is made https; a path, query, user name or port is dropped (only the homepage is ever read)."""
    if not isinstance(value, str) or not value.strip():
        return ""
    raw = value.strip()
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parts = urlsplit(raw)
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or "." not in host or len(host) > 100:
        return ""
    if not re.fullmatch(r"[a-z0-9.-]+", host) or host.replace(".", "").isdigit():
        return ""
    return f"https://{host}/"


def address(value, names=()):
    """A street address in ordinary capitals: "431 18TH STREET NW, WASHINGTON, DC, 20006" becomes "431 18th Street NW, Washington, DC 20006"."""
    plain = SPACE.sub(
        " ", html.unescape(TAGS.sub(" ", value or "")) if isinstance(value, str) else ""
    ).strip()
    plain = "".join(c for c in plain if c.isprintable())[:200]
    if not plain or not plain.isascii():
        return plain
    parts = [p.strip() for p in plain.split(",") if p.strip()]
    out = []
    for index, part in enumerate(parts):
        words = []
        for word in part.split():
            low = word.lower()
            if re.fullmatch(r"\d+(st|nd|rd|th)", low):
                words.append(low)
            elif low in ("nw", "ne", "sw", "se", "po", "pmb") or (
                index >= 1 and len(low) == 2 and low.isalpha()
            ):
                words.append(low.upper())
            else:
                words.append(low.capitalize())
        out.append(" ".join(words))
    if len(out) >= 3 and re.fullmatch(r"\d{5}", out[-1]) and len(out[-2]) == 2:
        out[-2:] = [f"{out[-2]} {out[-1]}"]
    return ", ".join(out)
