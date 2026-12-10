"""Forms: the extra sign-up fields (date of birth, 18+ and the door), the display name and the delete confirmation."""

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core import markets

from . import age
from .birthdate import BirthDateField
from .models import DOORS, User


class JoinFields(forms.Form):
    """Added to allauth's sign-up forms (ACCOUNT_SIGNUP_FORM_CLASS), so passkey sign-up has them too."""

    field_order = ["email", "birth_date", "city", "confirm_age", "door"]
    door = forms.ChoiceField(choices=DOORS, initial="member", widget=forms.HiddenInput)
    birth_date = BirthDateField(
        label=_("Date of birth"),
        help_text=_(
            "We use it only to check that you are old enough. It is never shown to other people."
        ),
    )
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The tick is asked of every adult. Only while the teen switch is ON can a valid date be under 18: then the tick is
        # checked in clean() against the date instead of by the browser, so with the switch OFF nothing differs from before.
        self.fields["confirm_age"].required = not age.teens_enabled()

    def clean(self):
        cleaned = super().clean()
        born = cleaned.get("birth_date")
        # With the switch OFF the field's own `required` has already said so, once: nothing more is added then.
        if age.teens_enabled() and born is not None and not cleaned.get("confirm_age"):
            if age.needs_tick(born, age.today_here()):
                self.add_error("confirm_age", self.fields["confirm_age"].error_messages["required"])
        return cleaned

    def signup(self, request, user):
        user.start = self.cleaned_data["door"]
        born = self.cleaned_data["birth_date"]
        user.birth_date = born
        if age.needs_tick(born, age.today_here(request)):
            user.adult_confirmed_at = timezone.now()  # only a person who is 18 or over confirms it
        user.city = self.cleaned_data.get("city", "").strip()
        user.country = markets.of(request)
        user.save(update_fields=["start", "birth_date", "adult_confirmed_at", "city", "country"])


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
