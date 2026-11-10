"""The contact form (slice L6b): a name, a reply address, the message and the agreement that we keep them to answer. The honeypot is read from the POST in views.py."""

from django import forms
from django.utils.translation import gettext_lazy as _


class ContactForm(forms.Form):
    name = forms.CharField(label=_("Your name"), max_length=80)
    email = forms.EmailField(label=_("Email address"), max_length=254)
    message = forms.CharField(
        label=_("Your message"), max_length=3000, widget=forms.Textarea(attrs={"rows": 6})
    )
    consent = forms.BooleanField(
        label=_(
            "I agree that Better Volunteer keeps my name, address and message to answer me, and for no other use."
        ),
        error_messages={"required": _("Please tick the box so that we may answer you.")},
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())
