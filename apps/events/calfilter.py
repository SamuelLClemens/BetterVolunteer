"""The calendar's filters (cause, place, need, length and time of day): read from the query string, applied to the days of one month in the visitor's market. The typed place is looked up by apps/nearme; nothing here reads or keeps a browser position."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.nearme import config as nearme_config
from apps.nearme import places

from . import causes
from .models import NEEDS

KM_PER_MILE = 1.609344
LENGTHS = [
    ("", _("Any length")),
    ("short", _("Up to 2 hours")),
    ("half", _("2 to 4 hours")),
    ("long", _("More than 4 hours")),
]
PARTS = [
    ("", _("Any time of day")),
    ("morning", _("Morning (before 12:00)")),
    ("afternoon", _("Afternoon (12:00 to 17:00)")),
    ("evening", _("Evening (from 17:00)")),
]
NAMES = ("cause", "near", "within", "need", "length", "part")


def length_of(event):
    """ "short" up to two hours, "half" up to four, otherwise "long"."""
    hours = (event.ends_at - event.starts_at).total_seconds() / 3600
    return "short" if hours <= 2 else "half" if hours <= 4 else "long"


def part_of(event):
    """The part of the day the day starts in, on the venue's own clock."""
    hour = event.local_start.hour
    return "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"


class CalendarFilters(forms.Form):
    """The filters of one visitor in one market; a value that is not on offer is ignored, a bad form never shows an error."""

    cause = forms.ChoiceField(label=_("Cause"), required=False)
    near = forms.CharField(
        required=False, max_length=80, widget=forms.TextInput(attrs={"autocomplete": "postal-code"})
    )
    within = forms.ChoiceField(label=_("Distance"), required=False)
    need = forms.ChoiceField(label=_("What the day asks"), required=False)
    length = forms.ChoiceField(label=_("Length"), required=False, choices=LENGTHS)
    part = forms.ChoiceField(label=_("Time of day"), required=False, choices=PARTS)

    def __init__(self, data, market):
        unit, values, default = nearme_config.settings().units.get(market, ("km", (25,), 25))
        data = data.copy()
        if not data.get("within"):
            data["within"] = str(
                default
            )  # the select shows the default distance, not its first choice
        super().__init__(data)
        self.market = market
        self.unit, self.default = unit, default
        names = {"mi": _("%(n)d miles"), "km": _("%(n)d km")}
        self.fields["cause"].choices = [("", _("Any cause")), *causes.choices()]
        self.fields["need"].choices = [("", _("Any need")), *NEEDS]
        self.fields["within"].choices = [(str(v), names[unit] % {"n": v}) for v in values]
        self.fields["near"].label = _("ZIP code or city") if market == "US" else _("City")
        self.is_valid()  # a bad value drops out of cleaned_data
        for name in self.fields:  # keep each field that is valid on its own
            self.cleaned_data.setdefault(name, "")
        self.typed = self.cleaned_data["near"].strip()
        self.place = places.locate(market, self.typed) if self.typed else None
        self.within = self.cleaned_data["within"] or str(default)

    @property
    def unknown_place(self):
        """True when a place was typed that the market's list does not hold (the filter is then not applied)."""
        return bool(self.typed) and self.place is None

    @property
    def radius_km(self):
        return int(self.within) * (KM_PER_MILE if self.unit == "mi" else 1)

    def active(self):
        """The filters that narrow the days, as (name, value) pairs in a fixed order."""
        got = []
        for name in ("cause", "need", "length", "part"):
            if self.cleaned_data[name]:
                got.append((name, self.cleaned_data[name]))
        if self.place:
            got.append(("near", self.typed))
            if self.within != str(self.default):
                got.append(("within", self.cleaned_data["within"]))
        return got

    @property
    def query(self):
        """The filters as a dict of query-string values, for the links that keep them."""
        values = dict(self.active())
        if self.unknown_place:
            values["near"] = self.typed  # keep what was typed so the person can correct it
        return values

    @property
    def narrowing(self):
        return bool(self.active())

    def relax(self):
        """Names of the active filters, as labels, for the empty state ("try removing ...")."""
        shown = {
            "cause": _("cause"),
            "near": _("place"),
            "need": _("what the day asks"),
            "length": _("length"),
            "part": _("time of day"),
        }
        return [shown[name] for name, _value in self.active() if name in shown]

    def keep(self, event):
        """True when the day passes every active filter."""
        data = self.cleaned_data
        if data["cause"] and data["cause"] not in event.cause_slugs:
            return False
        if data["need"] and event.need != data["need"]:
            return False
        if data["length"] and length_of(event) != data["length"]:
            return False
        if data["part"] and part_of(event) != data["part"]:
            return False
        if self.place:
            away = places.distance_km(
                self.place.latitude, self.place.longitude, event.latitude, event.longitude
            )
            if away > self.radius_km:
                return False
        return True

    def apply(self, found):
        """{date: [days]} without the days that fail a filter and without dates left empty."""
        if not self.narrowing:
            return found
        kept = {day: [e for e in events if self.keep(e)] for day, events in found.items()}
        return {day: events for day, events in kept.items() if events}
