"""Forms of job openings: the team's posting form (plain text, https link or contact), the public filters and the report form."""

from datetime import timedelta
from urllib.parse import urlsplit

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.events import causes

from . import config
from .models import KINDS


class JobForm(forms.Form):
    title = forms.CharField(label=_("Job title"), max_length=120)
    summary = forms.CharField(
        label=_("About the job"),
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 6}),
        help_text=_(
            "Describe the work and what it needs. Describe the role, not the person: do not state a preference based on age, sex, religion, nationality, disability or family status."
        ),
    )
    kind = forms.ChoiceField(label=_("Type"), choices=KINDS)
    cause = forms.ChoiceField(label=_("Cause"), required=False)
    city = forms.CharField(label=_("City"), max_length=80, required=False)
    remote = forms.BooleanField(label=_("This job can be done remotely"), required=False)
    apply_url = forms.URLField(
        label=_("Link to apply"),
        max_length=500,
        required=False,
        assume_scheme="https",
        help_text=_(
            "An https address on your own site. Applicants go there; we store nothing about them."
        ),
    )
    contact = forms.CharField(
        label=_("Or how to contact you"),
        max_length=200,
        required=False,
        help_text=_(
            "For example an email address or a phone number of your team. Shown to everyone."
        ),
    )
    expires_on = forms.DateField(
        label=_("Show until"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cause"].choices = [("", _("No cause")), *causes.choices()]
        if "expires_on" not in self.initial:
            days = config.settings().default_days
            self.initial["expires_on"] = timezone.localdate() + timedelta(days=days)

    def clean_apply_url(self):
        url = self.cleaned_data["apply_url"].strip()
        if not url:
            return ""
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            raise forms.ValidationError(_("Use an https address without a user name or password."))
        return url

    def clean(self):
        data = super().clean()
        if not data.get("apply_url") and not (data.get("contact") or "").strip():
            raise forms.ValidationError(_("Give a link to apply or a way to contact you."))
        if not data.get("remote") and not (data.get("city") or "").strip():
            self.add_error("city", _("Give a city, or tick that the job can be done remotely."))
        return data


class FilterForm(forms.Form):
    """Cause, type, place and distance, read from the query string; a value that is not on offer is ignored."""

    cause = forms.ChoiceField(label=_("Cause"), required=False)
    kind = forms.ChoiceField(label=_("Type"), required=False)
    place = forms.CharField(required=False, max_length=80)
    radius = forms.ChoiceField(label=_("Distance"), required=False)
    remote = forms.BooleanField(label=_("Remote only"), required=False)

    def __init__(self, data, market):
        super().__init__(data)
        unit, values, default = config.settings().units[market]
        self.unit, self.default = unit, default
        self.fields["cause"].choices = [("", _("Any cause")), *causes.choices()]
        self.fields["kind"].choices = [("", _("Any type")), *KINDS]
        names = {"mi": _("%(n)d miles"), "km": _("%(n)d km")}
        self.fields["radius"].choices = [(str(v), names[unit] % {"n": v}) for v in values]
        self.fields["place"].label = _("ZIP code or city") if market == "US" else _("City")

    def value(self, name):
        """The cleaned value of one field, or its default when missing or not on offer."""
        self.is_valid()
        if not hasattr(self, "cleaned_data"):
            self.cleaned_data = {}
        for key in self.fields:  # keep each field that is valid on its own
            if key not in self.errors and key not in self.cleaned_data:
                self.cleaned_data[key] = self.fields[key].clean(self.data.get(key, ""))
        got = self.cleaned_data.get(name, "") if name not in self.errors else ""
        return got or (str(self.default) if name == "radius" else "")


class ReportForm(forms.Form):
    reason = forms.ChoiceField(label=_("Why are you reporting this?"), widget=forms.RadioSelect)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = [(c, _(label)) for c, label in config.settings().reasons]
