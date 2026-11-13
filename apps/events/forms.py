"""The volunteer day form: what, when (in the venue's time zone), whether it repeats (a new day only), where (a pasted pin) and how many places."""

import re
from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone
from django.utils.timezone import make_aware
from django.utils.translation import gettext_lazy as _

from apps.core import country

from . import causes, recurrence
from .models import (
    DEFAULT_RADIUS,
    DEFAULT_TIMEZONE,
    MAX_RADIUS,
    MIN_RADIUS,
    NEEDS,
    TIMEZONES,
    Event,
)

PIN = re.compile(r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")
LOCAL = "%Y-%m-%dT%H:%M"  # what a datetime-local input sends and shows
MAX_HOURS = 24


def parse_pin(text):
    """(latitude, longitude) from "32.0853, 34.7818" (as copied from a maps app), or None."""
    match = PIN.match(text or "")
    if not match:
        return None
    lat, lng = (Decimal(part).quantize(Decimal("0.000001")) for part in match.groups())
    return (lat, lng) if abs(lat) <= 90 and abs(lng) <= 180 else None


def zone_choices(code):
    """The time zones of a day form with the country's own first, in the order data/countries/<cc>/country.json gives them (the first is the default); a nonprofit may still pick another, for a day it holds elsewhere."""
    own = country.time_zones(code)
    named = dict(TIMEZONES)
    return [(zone, named[zone]) for zone in own if zone in named] + [
        pair for pair in TIMEZONES if pair[0] not in own
    ]


class DayForm(forms.ModelForm):
    causes = forms.MultipleChoiceField(
        label=_("Causes"),
        choices=[],
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Optional. Pick what this day helps with."),
    )
    repeat = forms.ChoiceField(
        label=_("Repeat"),
        choices=recurrence.REPEATS,
        initial="none",
        required=False,
        help_text=_(
            "Optional. Every repeat is a day of its own: you can change or cancel any one without touching the others."
        ),
    )
    repeat_until = forms.DateField(
        label=_("Repeat until"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        help_text=_("The last date a day may fall on, at most a year after the first day."),
    )
    pin = forms.CharField(
        label=_("Venue pin (latitude, longitude)"),
        help_text=_(
            "In a maps app, press and hold the venue, then copy the two numbers. Or stand at the venue and tap Use my location."
        ),
        widget=forms.TextInput(
            attrs={"dir": "ltr", "autocomplete": "off"}
        ),  # numbers read left to right in every language
    )
    radius_m = forms.IntegerField(
        label=_("Check-in distance (metres)"),
        min_value=MIN_RADIUS,
        max_value=MAX_RADIUS,
        initial=DEFAULT_RADIUS,
        help_text=_("How close volunteers must be to the pin to check in."),
    )
    need = forms.ChoiceField(
        label=_("What the day asks of volunteers"),
        required=False,
        choices=[("", _("Not said")), *NEEDS],
        help_text=_("Optional. Lets volunteers filter the calendar by what a day asks of them."),
    )
    capacity = forms.IntegerField(
        label=_("Places"),
        min_value=1,
        required=False,
        help_text=_("Optional. Leave empty for no limit."),
    )

    class Meta:
        model = Event
        fields = [
            "title",
            "description",
            "causes",
            "timezone",
            "starts_at",
            "ends_at",
            "repeat",
            "repeat_until",
            "venue_name",
            "address",
            "city",
            "country",
            "pin",
            "radius_m",
            "need",
            "capacity",
        ]
        labels = {
            "title": _("Title"),
            "description": _("What volunteers will do"),
            "timezone": _("Time zone of the venue"),
            "starts_at": _("Starts"),
            "ends_at": _("Ends"),
            "venue_name": _("Venue name"),
            "address": _("Street address"),
            "city": _("City"),
            "country": _("Country"),
        }
        help_texts = {
            "starts_at": _(
                "On the venue's clock. Volunteers filter the calendar by time of day, read from this."
            ),
            "ends_at": _(
                "On the venue's clock. Volunteers filter the calendar by length, read from the start and this end."
            ),
        }
        widgets = {
            "title": forms.TextInput(
                attrs={"dir": "auto"}
            ),  # the text a person types sets its own direction
            "venue_name": forms.TextInput(attrs={"dir": "auto"}),
            "address": forms.TextInput(attrs={"dir": "auto"}),
            "city": forms.TextInput(attrs={"dir": "auto"}),
            "description": forms.Textarea(attrs={"rows": 6, "dir": "auto"}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=LOCAL),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=LOCAL),
        }

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["causes"].choices = causes.choices()
        self.fields["timezone"].choices = zone_choices(org.country)  # the country's own zones first
        self.times = []  # the days of a series (recurrence.occurrences); empty for a day that does not repeat
        event = self.instance
        if event.pk:
            del (
                self.fields["repeat"],
                self.fields["repeat_until"],
            )  # a day that exists never becomes a series
            self.initial["starts_at"] = event.local_start.replace(tzinfo=None)
            self.initial["ends_at"] = event.local_end.replace(tzinfo=None)
            self.initial["pin"] = f"{event.latitude:.6f}, {event.longitude:.6f}"
            self.initial["causes"] = event.cause_slugs
        else:
            self.initial.setdefault("timezone", DEFAULT_TIMEZONE.get(org.country, "UTC"))
            self.initial.setdefault("country", org.country)
            self.initial.setdefault("city", org.city)

    def clean_pin(self):
        pin = parse_pin(self.cleaned_data["pin"])
        if pin is None:
            raise forms.ValidationError(
                _("Enter two numbers like 32.0853, 34.7818 (latitude, then longitude).")
            )
        return pin

    def clean(self):
        data = super().clean()
        zone, starts, ends = data.get("timezone"), data.get("starts_at"), data.get("ends_at")
        if not (zone and starts and ends):
            return data
        # The inputs carry no zone: read them on the venue's clock, whatever the server's own is.
        tz = Event(timezone=zone).tz
        starts = make_aware(starts.replace(tzinfo=None), tz)
        ends = make_aware(ends.replace(tzinfo=None), tz)
        if ends <= starts:
            self.add_error("ends_at", _("The day must end after it starts."))
        elif ends - starts > timedelta(hours=MAX_HOURS):
            self.add_error("ends_at", _("A volunteer day lasts at most 24 hours."))
        elif ends <= timezone.now():
            self.add_error("ends_at", _("The day must end in the future."))
        elif not self.instance.pk and starts <= timezone.now():
            self.add_error("starts_at", _("The day must start in the future."))
        data["starts_at"], data["ends_at"] = starts, ends
        if not self.errors:
            self.times = self._repeats(data, tz)
        return data

    def _repeats(self, data, tz):
        """The days of the series once the first day is valid ([] for a day that does not repeat); a mistake goes on the date field."""
        repeat, until = data.get("repeat") or "none", data.get("repeat_until")
        if repeat == "none" or "repeat" not in self.fields:
            return []
        if until is None:
            self.add_error("repeat_until", _("Choose the date the repeats end."))
            return []
        first = data["starts_at"].astimezone(tz).date()
        if until > first + timedelta(days=recurrence.MAX_SPAN_DAYS):
            self.add_error("repeat_until", _("Repeats can run for at most a year."))
            return []
        found = recurrence.occurrences(data["starts_at"], data["ends_at"], tz, repeat, until)
        if len(found) < 2:
            self.add_error(
                "repeat_until",
                _(
                    "That date comes before the first repeat. Choose a later date, or choose Does not repeat."
                ),
            )
            return []
        return found

    def day_data(self):
        """The cleaned fields of the day itself (the causes go to the service separately)."""
        data = {name: self.cleaned_data[name] for name in self.Meta.fields if name in self.fields}
        for name in ("causes", "pin", "repeat", "repeat_until"):
            data.pop(name, None)
        data["latitude"], data["longitude"] = self.cleaned_data["pin"]
        return data
