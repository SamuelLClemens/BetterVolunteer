"""The near-me search form (a plain GET) and the causes form of a nonprofit's team."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.events import causes

from .config import settings


class SearchForm(forms.Form):
    """Cause, a typed place and a distance, read from the query string; a value that is not on offer is ignored."""

    what = forms.ChoiceField(label=_("Show"), required=False)
    cause = forms.ChoiceField(label=_("Cause"), required=False)
    place = forms.CharField(
        required=False, max_length=80, widget=forms.TextInput(attrs={"autocomplete": "postal-code"})
    )
    radius = forms.ChoiceField(label=_("Distance"), required=False)

    def __init__(self, data, market):
        super().__init__(data)
        unit, values, _default = settings().units[market]
        self.unit = unit
        self.default = _default
        self.fields["what"].choices = [
            ("nonprofits", _("Nonprofits")),
            ("days", _("Volunteer days")),
            ("perks", _("Perks")),
        ]
        self.fields["cause"].choices = [("", _("Any cause")), *causes.choices()]
        names = {"mi": _("%(n)d miles"), "km": _("%(n)d km")}
        self.fields["radius"].choices = [(str(v), names[unit] % {"n": v}) for v in values]
        self.fields["place"].label = _("ZIP code or city") if market == "US" else _("City")

    def value(self, name):
        """The cleaned value of one field, or its default when it is missing or not on offer."""
        if not self.is_valid():
            self.cleaned_data = {k: "" for k in self.fields}
            for key in self.fields:  # keep each field that is valid on its own
                if key not in self.errors:
                    self.cleaned_data[key] = self.fields[key].clean(self.data.get(key, ""))
        got = self.cleaned_data.get(name, "")
        default = {"radius": str(self.default), "what": "nonprofits"}.get(name, "")
        return got or default


class CausesForm(forms.Form):
    causes = forms.MultipleChoiceField(
        label=_("Causes"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Up to five. Volunteers searching by cause find you here."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["causes"].choices = causes.choices()
