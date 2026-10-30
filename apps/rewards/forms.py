"""The pledge form: what the business sells, where the shop is (an address and a pin) and, the first time, accepting the 5% terms."""

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.events.forms import parse_pin

from . import perkdata


class PledgeForm(forms.Form):
    category = forms.ChoiceField(label=_("What does your business sell?"), choices=[])
    address = forms.CharField(
        label=_("Shop address"),
        max_length=160,
        help_text=_("As a customer would read it: street, number and city."),
    )
    pin = forms.CharField(
        label=_("Shop pin (latitude, longitude)"),
        help_text=_(
            "In a maps app, press and hold your shop, then copy the two numbers. Or stand in the shop and tap Use my location."
        ),
        widget=forms.TextInput(attrs={"dir": "ltr", "autocomplete": "off"}),
    )
    accept = forms.BooleanField(required=False, label=_("I accept the 5% pledge terms above."))

    def __init__(self, *args, needs_accept=True, pledge=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].choices = perkdata.categories()
        self.needs_accept = needs_accept
        if not needs_accept:
            del self.fields["accept"]  # already accepted: only the shop details change
        if pledge is not None:
            self.initial.update(
                category=pledge.category,
                address=pledge.address,
                pin=f"{pledge.latitude:.6f}, {pledge.longitude:.6f}",
            )

    def clean_pin(self):
        pin = parse_pin(self.cleaned_data["pin"])
        if pin is None:
            raise forms.ValidationError(
                _("Enter two numbers like 32.0853, 34.7818 (latitude, then longitude).")
            )
        return pin

    def clean(self):
        data = super().clean()
        if self.needs_accept and not data.get("accept"):
            self.add_error("accept", _("Tick the box to take the pledge."))
        return data

    def details(self):
        """The shop details as the rules take them."""
        latitude, longitude = self.cleaned_data["pin"]
        return {
            "category": self.cleaned_data["category"],
            "address": self.cleaned_data["address"],
            "latitude": latitude,
            "longitude": longitude,
        }
