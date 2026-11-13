"""The choices Find offers: commitment, weekday or weekend, Good for (only the values the switches allow) and the language spoken at an opportunity."""

from django.conf import settings as django_settings
from django.utils.translation import get_language_info
from django.utils.translation import gettext_lazy as _

from apps.core import country
from apps.events.calfilter import LENGTHS, PARTS  # noqa: F401

from . import config

TABS = [
    ("opportunities", _("Opportunities")),
    ("nonprofits", _("Nonprofits")),
    ("perks", _("Perks")),
]
COMMITS = [
    ("one", _("One-off day")),
    ("repeating", _("Repeating")),
    ("ongoing", _("Ongoing role")),
]
DOWS = [("weekday", _("Weekdays")), ("weekend", _("Weekends"))]
REST = ("rest", _("Not on Shabbat or holidays"))
GOOD_FOR = [
    ("groups", _("Groups")),
    ("access", _("Accessible")),
    ("families", _("Families with children")),
    ("teens", _("Teens")),
]


def dows(market):
    """The choices of the Days filter in a country: weekdays, weekends and, where the country has days of rest on file (Israel), "Not on Shabbat or holidays" (slice CS4)."""
    return [*DOWS, REST] if country.rest(market) else list(DOWS)


def good_for():
    """(key, label) for the Good for values that are switched on."""
    allowed = config.settings().good_for
    return [(key, label) for key, label in GOOD_FOR if allowed.get(key)]


def languages():
    """(code, name) for every language the site is written in, each named in the language of the page (Django's own catalogue holds the names): the languages a nonprofit may say are spoken."""
    return [
        (code, get_language_info(code)["name_translated"])
        for code, _name in django_settings.LANGUAGES
    ]


def pack(values):
    """The stored form of a list of keys: ",a,b," (so a lookup for ",a," never matches a longer key), or "" for none."""
    values = list(dict.fromkeys(values))
    return f",{','.join(values)}," if values else ""


def unpack(text):
    return [part for part in text.split(",") if part]
