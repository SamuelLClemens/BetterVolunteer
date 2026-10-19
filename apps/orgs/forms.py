"""Forms: register or edit an organization's page, and invite someone to the team."""

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import ROLES, Organization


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
    class Meta(OrganizationForm.Meta):
        fields = ["kind", *OrganizationForm.Meta.fields]
        labels = {**OrganizationForm.Meta.labels, "kind": _("Registering as")}


class InviteForm(forms.Form):
    email = forms.EmailField(label=_("Email address"))
    role = forms.ChoiceField(label=_("Role"), choices=ROLES)

    def __init__(self, *args, roles, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [(code, label) for code, label in ROLES if code in roles]
        self.fields["role"].initial = "staff"  # the least access is the default
