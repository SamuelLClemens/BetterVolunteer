"""Forms: join the waiting list (email, door, country, language, optional city and organisation, the versioned consent), the founding-partner form (the same list, door business, with the business's name, category and city) and remove an address. The honeypot is read from the POST in views.py, not declared here."""

from django import forms
from django.conf import settings
from django.utils.translation import get_language, get_language_info
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import DOORS
from apps.rewards import perkdata

from .models import COUNTRIES

# The wording a person agrees to. When it changes, raise `consent_version` in data/waitlist.json (a test pins the two together).
CONSENT = _(
    "I agree that Better Volunteer keeps these answers and emails me to confirm my place and, later, to tell me when I can join. I can remove my address at any time."
)
COUNTRY_CHOICES = [("", _("Choose a country")), *COUNTRIES]


def country_choices(market=None):
    """The country select: on a one-country site (BV-SEP1) the site's own country and "Another country", never the other site's country; with no market (staff, the two-country test mode) all of them."""
    if not market:
        return COUNTRY_CHOICES
    return [
        ("", _("Choose a country")),
        *(pair for pair in COUNTRIES if pair[0] in (market, "other")),
    ]


class _OwnCountry:
    """Mixin: a form built with `market` offers and accepts only that country and "other"."""

    def __init__(self, *args, market=None, **kwargs):
        super().__init__(*args, **kwargs)
        if market:
            self.fields["country"].choices = country_choices(market)


# Each language in its own script, as the footer shows them, so a person can find theirs on any page.
LANGUAGE_CHOICES = [
    (code, get_language_info(code)["name_local"]) for code, _name in settings.LANGUAGES
]


class JoinForm(_OwnCountry, forms.Form):
    email = forms.EmailField(label=_("Email address"), max_length=254)
    door = forms.ChoiceField(label=_("I am joining as"), choices=DOORS, initial="member")
    country = forms.ChoiceField(label=_("Country"), choices=COUNTRY_CHOICES)
    language = forms.ChoiceField(
        label=_("Preferred language"), choices=LANGUAGE_CHOICES, initial="en"
    )
    city = forms.CharField(label=_("City (optional)"), max_length=80, required=False)
    org_name = forms.CharField(
        label=_("Organisation name (optional)"), max_length=120, required=False
    )
    org_number = forms.CharField(
        label=_("Register number (optional)"),
        max_length=40,
        required=False,
        help_text=_("For a nonprofit or business: its number in the official register."),
    )
    consent = forms.BooleanField(
        label=CONSENT,
        error_messages={"required": _("Please tick the box so that we may email you.")},
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        data = super().clean()
        for name in ("city", "org_name", "org_number"):
            if name in data:
                data[name] = " ".join(data[name].split())
        return data


def partner_initial(market=None):
    """What the founding-partner form starts with: the page's own language (the confirmation email is written in it) and the site's own country (Israel for Hebrew where no site says otherwise)."""
    language = get_language() or "en"
    return {
        "language": language if language in dict(settings.LANGUAGES) else "en",
        "country": market or ("IL" if language == "he" else ""),
    }


class PartnerForm(_OwnCountry, forms.Form):
    """The founding-partner form (slice L6a): a business joins the waiting list as door business. The door is not asked: the view sets it. The language is the page's own, carried in a hidden field."""

    email = forms.EmailField(label=_("Email address"), max_length=254)
    org_name = forms.CharField(label=_("Business name"), max_length=120)
    category = forms.ChoiceField(
        label=_("What you sell"),
        choices=[("", _("Choose a category")), *perkdata.categories()],
    )
    country = forms.ChoiceField(label=_("Country"), choices=COUNTRY_CHOICES)
    city = forms.CharField(label=_("City"), max_length=80)
    language = forms.ChoiceField(choices=LANGUAGE_CHOICES, widget=forms.HiddenInput, initial="en")
    consent = forms.BooleanField(
        label=CONSENT,
        error_messages={"required": _("Please tick the box so that we may email you.")},
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        data = super().clean()
        for name in ("city", "org_name"):
            if name in data:
                data[name] = " ".join(data[name].split())
        return data


class RemoveForm(forms.Form):
    email = forms.EmailField(label=_("Email address"), max_length=254)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class InviteNextForm(forms.Form):
    """Staff: how many of the next confirmed addresses to invite, optionally from one country, city or language (L9)."""

    count = forms.IntegerField(min_value=1, label="How many to invite")
    country = forms.ChoiceField(choices=[("", "Any country"), *COUNTRIES], required=False)
    city = forms.CharField(
        max_length=80, required=False, label="City (exact name, any letter case)"
    )
    language = forms.ChoiceField(
        choices=[("", "Any language"), *settings.LANGUAGES], required=False
    )
