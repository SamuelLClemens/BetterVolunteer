"""The form on one volunteer's page (NP2): tags, and the private note while notes are switched on."""

from django import forms
from django.utils.translation import gettext_lazy as _


class VolunteerForm(forms.Form):
    tags = forms.CharField(
        label=_("Tags"),
        required=False,
        max_length=200,
        help_text=_(
            "Short words separated by commas, for example driver, kitchen, speaks Hebrew. Only your team sees them."
        ),
        widget=forms.TextInput(attrs={"dir": "auto"}),
    )
    note = forms.CharField(
        label=_("Private note"),
        required=False,
        max_length=500,
        help_text=_(
            "Only your team can read this. Write only what helps you plan: never health, religion, politics or details about a child."
        ),
        widget=forms.Textarea(attrs={"rows": 4, "dir": "auto"}),
    )

    def __init__(self, *args, notes=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not notes:
            del self.fields["note"]
