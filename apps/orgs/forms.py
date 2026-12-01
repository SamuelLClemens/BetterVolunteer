"""Forms: register or edit an organization's page, give the reviewer a document, and invite someone to the team."""

import json

from django import forms
from django.utils.translation import gettext_lazy as _

from . import documents, profile
from .models import COUNTRIES, DOCUMENT_KINDS, ROLES, Organization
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


class ProfileForm(OrganizationForm):
    """Editing the public page: the registration details, plus (NP1, while its switch is on) the team's own public contact."""

    class Meta(OrganizationForm.Meta):
        fields = [*OrganizationForm.Meta.fields, "contact_email", "contact_phone"]
        labels = {
            **OrganizationForm.Meta.labels,
            "contact_email": _("Public contact email"),
            "contact_phone": _("Public phone number"),
        }
        help_texts = {
            **OrganizationForm.Meta.help_texts,
            "contact_email": _(
                "Optional. Shown to everyone on your public page, so use an address meant for the public."
            ),
            "contact_phone": _("Optional. Shown to everyone on your public page."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not profile.contact_open(self.instance):  # a business has its own switch (BZ1)
            del self.fields["contact_email"], self.fields["contact_phone"]


class RegisterForm(OrganizationForm):
    """Registration: the details plus, for nonprofits in a country with a loaded register, the register number."""

    identifier = forms.CharField(
        required=False,
        max_length=40,
        label=_("Registry number (optional)"),
        help_text=_(
            "A nonprofit can give its registration number to speed up the review. Leave it empty if your country has none."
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

    def __init__(self, *args, market=None, **kwargs):
        super().__init__(*args, **kwargs)
        if market and not self.is_bound and "country" not in (kwargs.get("initial") or {}):
            self.initial["country"] = (
                market  # the model's own default (Israel) must not name another site's number
            )
        if market:  # M1: the country choice offers the visitor's market, "another country", and the country the address or the form already named (a shared claim link keeps working)
            keep = {market, "other", str(self["country"].value() or "")}
            self.fields["country"].choices = [pair for pair in COUNTRIES if pair[0] in keep]
        self.hints = {
            code: {"label": str(a.label), "help": str(a.help_text)}
            for code in ADAPTERS
            if (a := registry.adapter(code))
        }
        country = self["country"].value() or market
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


class ClaimDocumentForm(forms.Form):
    """One document for the reviewer: what it is, and a PDF, JPG or PNG that the rules check by content."""

    kind = forms.ChoiceField(label=_("What is this document?"), choices=DOCUMENT_KINDS)
    document = forms.FileField(
        label=_("File"),
        help_text=_(
            "PDF, JPG or PNG, up to 5 MB. Only our review team can open it, and we delete it once we have decided."
        ),
        widget=forms.FileInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png"}),
    )

    def clean_document(self):
        upload = self.cleaned_data["document"]
        try:
            documents.check(upload)
        except documents.DocumentError as error:
            raise forms.ValidationError(str(error)) from error
        return upload


class InviteForm(forms.Form):
    email = forms.EmailField(label=_("Email address"))
    role = forms.ChoiceField(label=_("Role"), choices=ROLES)

    def __init__(self, *args, roles, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [(code, label) for code, label in ROLES if code in roles]
        self.fields["role"].initial = "staff"  # the least access is the default
