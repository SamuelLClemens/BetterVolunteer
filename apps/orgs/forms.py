"""Forms: register or edit an organization's page, and invite someone to the team."""

import json

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import ROLES, Organization
from .registry import ADAPTERS, InvalidIdentifier
from .registry import services as registry


class OrganizationForm(forms.ModelForm):
    class Meta:
        model = Organization
        fields = ["name", "summary", "description", "country", "city", "website"]
        labels = {
            "name": _("Name"),
            "summary": _("One-line summary"),
            "description": _("About"),
            "country": _("Country"),
            "city": _("City"),
            "website": _("Website"),
        }
        help_texts = {
            "summary": _("Shown under the name, for example what you do or who you help."),
            "website": _("Optional. Starts with https://"),
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}


class RegisterForm(OrganizationForm):
    """Registration: the details plus, for nonprofits in a country with a loaded register, the register number."""

    identifier = forms.CharField(
        required=False,
        max_length=40,
        label=_("Registry number (optional)"),
        help_text=_(
            "Nonprofits in the United States and Israel can give their EIN or amuta number to speed up the review. Leave it empty in another country."
        ),
    )
    field_order = [
        "kind",
        "name",
        "summary",
        "description",
        "country",
        "identifier",
        "city",
        "website",
    ]

    class Meta(OrganizationForm.Meta):
        fields = ["kind", *OrganizationForm.Meta.fields]
        labels = {**OrganizationForm.Meta.labels, "kind": _("Registering as")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hints = {
            code: {"label": str(a.label), "help": str(a.help_text)}
            for code in ADAPTERS
            if (a := registry.adapter(code))
        }
        country = self["country"].value()
        if country in self.hints:  # the box already says which number this country wants
            self.fields["identifier"].label = self.hints[country]["label"]
            self.fields["identifier"].help_text = self.hints[country]["help"]

    @property
    def hints_json(self):
        """The label and help per country with a loaded register, for the small script that follows the country choice."""
        return json.dumps(self.hints, ensure_ascii=False)

    def clean(self):
        data = super().clean()
        adapter = registry.adapter(data.get("country"))
        if data.get("kind") != "nonprofit" or adapter is None:
            data["identifier"] = (
                ""  # no register to check against: the manual review flow, as before
            )
        elif data.get("identifier"):
            try:
                data["identifier"] = adapter.clean(data["identifier"])
            except InvalidIdentifier as error:
                self.add_error("identifier", str(error))
        return data


class InviteForm(forms.Form):
    email = forms.EmailField(label=_("Email address"))
    role = forms.ChoiceField(label=_("Role"), choices=ROLES)

    def __init__(self, *args, roles, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [(code, label) for code, label in ROLES if code in roles]
        self.fields["role"].initial = "staff"  # the least access is the default
