"""The proposal form (slice EV1): what, when (on the venue's clock), where (a pasted pin in a public place), how many places, and the typed name that signs the host statement."""

from datetime import timedelta

from django import forms
from django.utils import timezone
from django.utils.timezone import make_aware
from django.utils.translation import gettext_lazy as _

from apps.events.forms import LOCAL, MAX_HOURS, parse_pin, zone_choices
from apps.events.models import DEFAULT_RADIUS, DEFAULT_TIMEZONE, MAX_RADIUS, MIN_RADIUS, Event

from . import config, rules


class ProposalForm(forms.Form):
    host = forms.ModelChoiceField(label=_("Nonprofit that would host the day"), queryset=None)
    business = forms.ModelChoiceField(
        label=_("Propose as"), queryset=None, required=False, empty_label=_("Myself")
    )
    title = forms.CharField(label=_("Title"), widget=forms.TextInput(attrs={"dir": "auto"}))
    description = forms.CharField(
        label=_("What volunteers will do"), widget=forms.Textarea(attrs={"rows": 5, "dir": "auto"})
    )
    timezone = forms.ChoiceField(label=_("Time zone of the venue"), choices=[])
    starts_at = forms.DateTimeField(
        label=_("Starts"),
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=LOCAL),
    )
    ends_at = forms.DateTimeField(
        label=_("Ends"), widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=LOCAL)
    )
    venue_name = forms.CharField(label=_("Venue name"), max_length=120)
    address = forms.CharField(label=_("Street address"), max_length=200)
    city = forms.CharField(label=_("City"), max_length=80)
    pin = forms.CharField(
        label=_("Venue pin (latitude, longitude)"),
        widget=forms.TextInput(attrs={"dir": "ltr", "autocomplete": "off"}),
        help_text=_("In a maps app, press and hold the venue, then copy the two numbers."),
    )
    radius_m = forms.IntegerField(
        label=_("Check-in distance (metres)"),
        min_value=MIN_RADIUS,
        max_value=MAX_RADIUS,
        initial=DEFAULT_RADIUS,
    )
    capacity = forms.IntegerField(label=_("Places"), min_value=1, required=False)
    public_place = forms.BooleanField(
        label=_(
            "The place is public and open to anyone (a park, a street, a hall with open doors)."
        ),
    )
    typed_name = forms.CharField(
        label=_("Your full name"),
        max_length=120,
        help_text=_(
            "Typing your name accepts the host statement above. It is saved with its version."
        ),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["host"].queryset = rules.hosts()
        self.fields["business"].queryset = rules.businesses_of(user)
        self.fields["title"].max_length = config.title_max()
        self.fields["description"].max_length = config.description_max()
        code = self.initial.get("country", "US")
        self.fields["timezone"].choices = zone_choices(code)
        self.initial.setdefault("timezone", DEFAULT_TIMEZONE.get(code, "UTC"))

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
        if zone and starts and ends:
            tz = Event(timezone=zone).tz  # the inputs carry no zone: read them on the venue's clock
            starts = make_aware(starts.replace(tzinfo=None), tz)
            ends = make_aware(ends.replace(tzinfo=None), tz)
            if ends <= starts:
                self.add_error("ends_at", _("The day must end after it starts."))
            elif ends - starts > timedelta(hours=MAX_HOURS):
                self.add_error("ends_at", _("A volunteer day lasts at most 24 hours."))
            elif starts <= timezone.now():
                self.add_error("starts_at", _("The day must start in the future."))
            data["starts_at"], data["ends_at"] = starts, ends
        return data

    def day_data(self):
        """The fields the service stores (the host, the business and the signature go separately)."""
        keep = (
            "title",
            "description",
            "starts_at",
            "ends_at",
            "timezone",
            "venue_name",
            "address",
            "city",
            "radius_m",
            "capacity",
        )
        data = {name: self.cleaned_data[name] for name in keep}
        data["latitude"], data["longitude"] = self.cleaned_data["pin"]
        data["place_country"] = self.cleaned_data["host"].country
        return data
