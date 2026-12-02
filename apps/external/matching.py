"""Two small rules for imported entries: match the organiser's name to a registered organisation (exact name after folding case and punctuation, same country, approved nonprofits only, never a guess), and strip anything that looks like an email address or a phone number from stored text (we keep no personal data from a source)."""

import re
import unicodedata

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w])[(+]?\+?\d[\d\s().-]{6,}\d(?![\w])")
_SPACE = re.compile(r"\s+")
_PUNCT = re.compile(r"[^\w\s]")
_EM_DASH = re.compile(
    r"\s*" + chr(0x2014) + r"\s*"
)  # the character built from its code, so no source file holds it


def _phone(match):
    """A digit run is a phone number when it holds 9 digits or more (a date such as 2030-03-10 holds 8)."""
    return " " if sum(c.isdigit() for c in match.group()) >= 9 else match.group()


def plain(text):
    """The text with each em dash turned into a comma (this site never shows one), spaces folded."""
    return _SPACE.sub(" ", _EM_DASH.sub(", ", text or "")).strip()


def scrub(text):
    """The text without email addresses or phone-like digit runs or em dashes; spaces folded again."""
    text = _PHONE.sub(_phone, _EMAIL.sub(" ", plain(text)))
    return _SPACE.sub(" ", text).strip(" ,;:-")


def fold(name):
    """A name compared without case, accents, punctuation or extra spaces ("The Food Bank, Inc." and "the food bank inc" agree)."""
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return _SPACE.sub(" ", _PUNCT.sub(" ", text)).strip()


def directory(country):
    """{folded name: organisation id} for the approved nonprofits of one country; a name two organisations share is left out, so no entry links to the wrong one."""
    from apps.orgs.models import Organization  # noqa: PLC0415  (keeps this module free of model imports at load)

    seen, shared = {}, set()
    rows = Organization.objects.filter(country=country, kind="nonprofit", status="approved")
    for pk, name in rows.values_list("pk", "name"):
        key = fold(name)
        if not key:
            continue
        if key in seen and seen[key] != pk:
            shared.add(key)
        seen[key] = pk
    return {k: v for k, v in seen.items() if k not in shared}
