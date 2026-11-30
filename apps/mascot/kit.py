"""The mascot kit reader (TR2): the character's name and poses from data/mascot.json and the folder static/brand/mascot/ they point into. Only this module and the data file know a file name; every page places a pose through the `mascot` template tag."""

from dataclasses import dataclass

from django.conf import settings as conf
from django.templatetags.static import static
from django.utils.translation import get_language_bidi, gettext

from apps.core import data

FOLDER = "brand/mascot"  # inside static/; replacing the character means new files here and a new data file
SIZES = ("sm", "md", "lg")
SQUARE = 200  # the kit's pictures are square unless a pose names its own width and height


@dataclass(frozen=True)
class Pose:
    key: str
    url: str
    alt: str
    width: int
    height: int
    mirrored: bool  # a left-facing picture is wanted but only the right-facing one exists: the style sheet flips it


def settings():
    return data.load("mascot")


def enabled():
    return bool(settings().get("enabled"))


def il_globe():
    """True only on the Israeli instance (BV_COUNTRY=IL) while the switch `il_globe.enabled` of the data file is on (OFF as shipped): the head shows Europe, Africa and the Middle East instead of the Americas."""
    return conf.BV_COUNTRY == "IL" and bool(settings().get("il_globe", {}).get("enabled"))


def keys():
    """The poses the kit holds, in the order of the data file (none while the kit is off)."""
    return list(settings().get("poses", {})) if enabled() else []


def name():
    """The character's name in the page's language."""
    raw = settings().get("name", "")
    return gettext(raw) if raw else ""


def _words(node):
    return node.get("label", "") if isinstance(node, dict) else (node or "")


def _size(entry, key):
    value = entry.get(key, SQUARE)
    return value if isinstance(value, int) and value > 0 else SQUARE


def alt_text(entry, character):
    """The picture's words in the page's language with the name put in (`%(name)s`); the name alone when a kit gives none."""
    raw = _words(entry.get("alt"))
    if not raw:
        return character
    try:
        return gettext(raw) % {"name": character}
    except (KeyError, TypeError, ValueError):  # a translation that broke its placeholder
        return character


def pose(key):
    """One pose for the page's language and direction, or None while the kit is off or lacks the pose or its file."""
    entry = settings().get("poses", {}).get(key) if enabled() else None
    if not entry or not entry.get("file"):
        return None
    if il_globe() and entry.get("il", {}).get("file"):
        entry = {
            **entry,
            "file": entry["il"]["file"],
            "rtl": entry["il"].get("rtl"),
        }  # the same pose with the Israel-facing globe
    right_to_left = get_language_bidi()
    drawn = bool(right_to_left and entry.get("rtl"))  # a picture drawn facing left needs no mirror
    try:
        url = static(f"{FOLDER}/{entry['rtl'] if drawn else entry['file']}")
    except ValueError:
        return None  # a deploy whose static manifest lacks the file: show nothing rather than break the page
    return Pose(
        key,
        url,
        alt_text(entry, name()),
        _size(entry, "width"),
        _size(entry, "height"),
        right_to_left and not drawn,
    )


def mark(default):
    """The header logo mark's address: `default` (the logo the page already names) unless the Israel-facing globe is on and the data file names a mark for it."""
    file = settings().get("il_globe", {}).get("mark") if il_globe() else None
    if not file:
        return default
    try:
        return static(f"{FOLDER}/{file}")
    except ValueError:
        return default  # a manifest without the file keeps today's logo
