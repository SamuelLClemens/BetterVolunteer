"""What a visitor asked for on the Find page, read from the address: every filter is a plain GET value, a value that is not on offer is dropped, and nothing here reads or keeps a browser position (the typed city or ZIP is the only place a request carries)."""

from datetime import date

from django.utils.http import urlencode
from django.utils.translation import gettext_lazy as _

from apps.events import calfilter, causes, skills
from apps.events.models import NEEDS
from apps.nearme import config as nearme_config
from apps.nearme import places

from . import options

KM_PER_MILE = 1.609344
MAX_MULTI = 8  # values kept of one multiple filter
FILTER_NAMES = (  # the order of the address, and what "clear all" removes
    "cause", "near", "within", "online", "from", "to", "dow", "part",
    "commit", "length", "need", "good", "skill", "lang",
)  # fmt: skip
SINGLE = ("near", "within", "online", "from", "to", "dow", "part", "commit", "length", "need")
MULTI = ("cause", "good", "skill", "lang")


def _pick(value, allowed, default=""):
    return value if value in allowed else default


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _many(data, name, allowed):
    got = [v for v in dict.fromkeys(data.getlist(name)) if v in allowed]
    return got[:MAX_MULTI]


class Find:
    """The filters of one visitor in one market (US or IL)."""

    def __init__(self, data, market):
        self.market = market
        unit, values, default = nearme_config.settings().units.get(market, ("km", (25,), 25))
        self.unit, self.radii, self.default_radius = unit, tuple(values), default
        self.tab = _pick(data.get("tab", ""), dict(options.TABS), "opportunities")
        self.view = "month" if data.get("view") == "month" else "list"
        self.cause = _many(data, "cause", {slug for slug, _x in causes.choices()})
        self.typed = data.get("near", "").strip()[:80]
        self.place = places.locate(market, self.typed) if self.typed else None
        within = data.get("within", "")
        self.within = int(within) if within in {str(v) for v in values} else default
        self.online = data.get("online") == "1"
        self.date_from = _day(data.get("from", ""))
        self.date_to = _day(data.get("to", ""))
        self.dow = _pick(data.get("dow", ""), dict(options.dows(market)))
        self.part = _pick(data.get("part", ""), {k for k, _x in calfilter.PARTS if k})
        self.commit = _pick(data.get("commit", ""), dict(options.COMMITS))
        self.length = _pick(data.get("length", ""), {k for k, _x in calfilter.LENGTHS if k})
        self.need = _pick(data.get("need", ""), dict(NEEDS))
        self.good = _many(data, "good", {k for k, _x in options.good_for()})
        self.skill = _many(data, "skill", set(skills.keys()))
        self.lang = _many(data, "lang", {code for code, _x in options.languages()})
        page = data.get("page", "")
        self.page = int(page) if page.isdigit() and 1 <= int(page) <= 999 else 1
        # `near` applies only while a place was found; online means "only online" so a place is not used with it
        self.near_on = self.place is not None and not self.online

    @property
    def unknown_place(self):
        return bool(self.typed) and self.place is None

    @property
    def radius_km(self):
        return self.within * (KM_PER_MILE if self.unit == "mi" else 1)

    def radius_choices(self):
        """[(value, label)] for the distances on offer, in miles (United States) or kilometres (Israel)."""
        names = {"mi": _("%(n)d miles"), "km": _("%(n)d km")}
        return [(str(v), str(names[self.unit]) % {"n": v}) for v in self.radii]

    def values(self):
        """{name: value or [values]} of the filters in use, in a fixed order."""
        got = {}
        for name in FILTER_NAMES:
            if name in ("within",):
                continue
            value = self._value(name)
            if value:
                got[name] = value
        if self.near_on and self.within != self.default_radius:
            got["within"] = str(self.within)
        return got

    def _value(self, name):
        if name == "near":
            return self.typed if self.place or self.unknown_place else ""
        attr = {"from": "date_from", "to": "date_to"}.get(name, name)
        value = getattr(self, attr)
        if name == "online":
            return "1" if value else ""
        if isinstance(value, date):
            return value.isoformat()
        return value

    @property
    def narrowing(self):
        """True when any filter narrows the opportunities."""
        return bool(self.values())

    @property
    def opens_more(self):
        """True when a filter other than place and distance is in use: only then does "More filters" start open (place and distance have their own fields above it)."""
        return any(name not in ("near", "within") for name in self.values())

    def query(self, **change):
        """The address of this search with the named parts changed (a part set to None or "" is removed); the tab stays, the page goes."""
        keep = {"tab": self.tab, **self.values()}
        if self.view == "month":
            keep["view"] = "month"
        for name, value in change.items():
            if value in (None, "", []):
                keep.pop(name, None)
            else:
                keep[name] = value
        return "?" + urlencode(keep, doseq=True)

    def canonical(self):
        """The saved form of the opportunity filters: no tab, view or page."""
        return urlencode(self.values(), doseq=True)

    def active_labels(self):
        """(label, address without it) for each narrowing filter: the chips that remove one."""
        names = {
            "cause": _("Interest"), "near": _("Place"), "online": _("Online"),
            "from": _("From"), "to": _("Until"), "dow": _("Days"), "part": _("Time of day"),
            "commit": _("Commitment"), "length": _("Length"), "need": _("What the day asks"), "good": _("Good for"),
            "skill": _("Skills"), "lang": _("Language"),
        }  # fmt: skip
        chips = []
        for name in self.values():
            if name == "within":
                continue
            gone = {name: None} | ({"within": None} if name == "near" else {})
            chips.append((names[name], self.query(**gone)))
        return chips

    def pairs(self):
        """(name, value) for every value in use, one pair per value (the hidden fields of a form that repeats the filters)."""
        return [
            (name, one)
            for name, value in self.values().items()
            for one in ([value] if isinstance(value, str) else value)
        ]

    @property
    def query_month(self):
        return self.query(view="month")

    @property
    def query_tab_opportunities(self):
        return self.query(tab="opportunities", view=None, page=None)

    @property
    def clear_url(self):
        return self.without(*self.values())

    def without(self, *names):
        """The address with these filters removed (used by Clear all)."""
        return self.query(**{name: None for name in names})
