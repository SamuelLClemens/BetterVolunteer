"""Forms: the extra sign-up fields (18+ and the door), the display name and the delete confirmation."""

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core import markets

from .models import DOORS, User


class JoinFields(forms.Form):
    """Added to allauth's sign-up forms (ACCOUNT_SIGNUP_FORM_CLASS), so passkey sign-up has them too."""

    field_order = ["email", "city", "confirm_age", "door"]
    door = forms.ChoiceField(choices=DOORS, initial="member", widget=forms.HiddenInput)
    city = forms.CharField(
        label=_("Your city (optional)"),
        help_text=_("Used only to show you volunteer days near you."),
        max_length=80,
        required=False,
    )
    confirm_age = forms.BooleanField(
        label=_("I am 18 years old or older"),
        error_messages={"required": _("Better Volunteer is for people aged 18 and over.")},
    )

    def signup(self, request, user):
        user.start = self.cleaned_data["door"]
        user.adult_confirmed_at = timezone.now()
        user.city = self.cleaned_data.get("city", "").strip()
        user.country = markets.of(request)
        user.save(update_fields=["start", "adult_confirmed_at", "city", "country"])


class DisplayNameForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["display_name"]
        labels = {"display_name": _("Name shown to others")}


class DeleteForm(forms.Form):
    email = forms.EmailField(label=_("Type your email address to confirm"))

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if email != self.user.email.lower():
            raise forms.ValidationError(_("That is not the email address of this account."))
        return email
