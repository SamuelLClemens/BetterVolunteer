"""The form a nonprofit's team fills to list or change one service (slice NP3): the fields and their widgets only. Every rule (limits, the lists, a way to reach the nonprofit) is `services.clean_fields`, so this form and a script obey the same ones."""

from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from . import config, services

FIELDS = (
    "need",
    "name",
    "summary",
    "eligibility",
    "languages",
    "access",
    "phone",
    "email",
    "website",
    "how_to_reach",
)


def _text(limit, **attrs):
    return forms.TextInput(attrs={"maxlength": limit, **attrs})


class ServiceForm(forms.Form):
    need = forms.ChoiceField(label=_("What it helps with"), required=False)
    name = forms.CharField(
        label=_("Name of the service"),
        required=False,
        widget=_text(services.LIMITS["name"]),
        help_text=_("For example: Weekly food pantry."),
    )
    summary = forms.CharField(
        label=_("What it offers"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": services.LIMITS["summary"]}),
        help_text=_("Two or three plain sentences."),
    )
    eligibility = forms.CharField(
        label=_("Who can use it"),
        required=False,
        widget=_text(services.LIMITS["eligibility"]),
        help_text=_("For example: Anyone who lives in the county."),
    )
    languages = forms.MultipleChoiceField(
        label=_("Languages the service is offered in"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    access = forms.MultipleChoiceField(
        label=_("Accessibility"), required=False, widget=forms.CheckboxSelectMultiple
    )
    phone = forms.CharField(
        label=_("Phone number"),
        required=False,
        widget=_text(30, inputmode="tel", autocomplete="off"),
        help_text=_("With the area code."),
    )
    email = forms.CharField(
        label=_("Email address"),
        required=False,
        widget=forms.EmailInput(attrs={"maxlength": 254, "autocomplete": "off"}),
    )
    website = forms.CharField(
        label=_("Web page of the service"),
        required=False,
        widget=_text(200, inputmode="url", autocomplete="off"),
        help_text=_("Starts with https://"),
    )
    how_to_reach = forms.CharField(
        label=_("Hours and how to come"),
        required=False,
        widget=_text(services.LIMITS["how_to_reach"]),
        help_text=_("A few words, for example: Tuesdays 9 to 12, no appointment."),
    )

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, **kwargs)
        self.org = org
        current = config.settings()
        self.fields["need"].choices = [("", _("Choose one"))] + [
            (item.key, gettext(item.label)) for item in current.needs
        ]
        self.fields["languages"].choices = [
            (item.key, gettext(item.label)) for item in current.languages
        ]
        self.fields["access"].choices = [(item.key, gettext(item.label)) for item in current.access]

    @staticmethod
    def initial_of(row):
        """The values of a saved service, for the form that changes it."""
        return {field: getattr(row, field) for field in FIELDS}

    def clean(self):
        data = super().clean()
        try:
            return services.clean_fields(self.org, data)
        except services.Invalid as bad:
            for field, message in bad.errors.items():
                self.add_error(field if field in self.fields else None, message)
        return data
