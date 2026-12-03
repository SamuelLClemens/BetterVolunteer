"""The pledge form (BZ4): the fields of `services.create` and `change`. Amounts are typed in whole money units and kept in cents or agorot; no field takes hours. What the rules refuse comes back next to the field it names."""

from decimal import Decimal

from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.levels.ladder import all_levels
from apps.orgs import metros

from . import config
from .models import AUDIENCES, CADENCES, KINDS

MONEY = {
    "face_value": "face_value_minor",
    "total": "total_minor",
    "member_limit": "member_limit_minor",
}


def _minor(value):
    return None if value is None else int((value * 100).to_integral_value())


class PledgeForm(forms.Form):
    kind = forms.ChoiceField(label=_("What do you give?"), choices=KINDS)
    title = forms.CharField(
        label=_("Title"),
        max_length=120,
        help_text=_("What a member reads first, for example: A free shirt."),
    )
    terms = forms.CharField(
        label=_("Terms"),
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_(
            "The page prints this exactly as you write it, under the words Stated by the business."
        ),
    )
    units = forms.IntegerField(label=_("How many items or services?"), required=False, min_value=1)
    face_value = forms.DecimalField(
        label=_("Value of one gift card"),
        required=False,
        min_value=Decimal(0),
        max_digits=12,
        decimal_places=2,
    )
    total = forms.DecimalField(
        label=_("Total you state"),
        required=False,
        min_value=Decimal(0),
        max_digits=12,
        decimal_places=2,
        help_text=_(
            "For gift cards, discounts and donations. The site does not check it and moves no money."
        ),
    )
    extra_percent = forms.IntegerField(
        label=_("Extra discount (percent, optional)"),
        required=False,
        min_value=1,
        max_value=100,
        help_text=_(
            "For a discount total only: the percent you take off beyond the base discount every Active member already gets. Your team sees a figure worked out from it."
        ),
    )
    member_limit = forms.DecimalField(
        label=_("Most for one member (optional)"),
        required=False,
        min_value=Decimal(0),
        max_digits=12,
        decimal_places=2,
        help_text=_(
            "For a discount total only. Stated on the page; the site does not count it per member."
        ),
    )
    cadence = forms.ChoiceField(
        label=_("How often (a donation only)"),
        required=False,
        choices=[("", "---------"), *CADENCES],
        help_text=_(
            "A donation to Better Volunteer's running costs is a promise recorded here: nothing is paid through the site and a donation buys nothing."
        ),
    )
    show_name = forms.BooleanField(
        label=_("Show our name as a supporter (a donation only)"),
        required=False,
        help_text=_(
            "Only after Better Volunteer has received it outside the site. The page says Supports Better Volunteer and never an amount."
        ),
    )
    options = forms.CharField(
        label=_("Sizes or choices (optional)"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text=_(
            "One per line, with how many of each, for example S: 20. They must add up to the number above. A member picks one and cannot type their own."
        ),
    )
    draw = forms.BooleanField(
        label=_("Give it by a draw"),
        required=False,
        help_text=_(
            "For one item, one service or one gift card. Members at the level enter, each with one equal entry, and one is drawn by chance on the last day. You see the name only after they accept."
        ),
    )
    audience = forms.ChoiceField(label=_("Who may claim it?"), choices=AUDIENCES, initial="all")
    level = forms.TypedChoiceField(
        label=_("Level"),
        coerce=int,
        choices=[],
        initial=0,
        help_text=_(
            "A level is a number of verified volunteer hours that decides who may claim. It is never a price."
        ),
    )
    metro = forms.ChoiceField(label=_("Where is it for?"), required=False, choices=[])
    starts_on = forms.DateField(
        label=_("First day"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    ends_on = forms.DateField(
        label=_("Last day"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["metro"].choices = [
            ("", gettext("Anywhere in the country")),
            *((m.id, m.name) for m in metros.for_country(business.country)),
        ]
        self.fields["level"].choices = [
            (0, gettext("Not needed (all members)")),
            *((lv.number, f"{lv.number} ({lv.fruit_name})") for lv in all_levels()),
        ]
        if not config.winners_enabled():
            del self.fields["draw"]  # BZ9 is off: the form is as it was

    def clean_options(self):
        found, seen = [], set()
        for line in self.cleaned_data["options"].splitlines():
            if not line.strip():
                continue
            label, _sep, count = line.replace(",", ":").rpartition(":")
            label = label.strip()
            if not label or len(label) > 30 or label in seen or not count.strip().isdigit():
                raise forms.ValidationError(
                    gettext("Each line is a name and a number, such as M: 40, and each name once.")
                )
            if int(count) < 1:
                raise forms.ValidationError(gettext("Each size needs at least one."))
            seen.add(label)
            found.append((label, int(count)))
        return found

    def pledge_fields(self):
        data = self.cleaned_data
        return {
            "kind": data["kind"],
            "title": data["title"].strip(),
            "terms": data["terms"].strip(),
            "units": data["units"],
            "face_value_minor": _minor(data["face_value"]),
            "total_minor": _minor(data["total"]),
            "cadence": data["cadence"],
            "show_name": data["show_name"],
            "extra_percent": data["extra_percent"],
            "member_limit_minor": _minor(data["member_limit"]),
            "options": data["options"],
            "audience": data["audience"],
            "level": data["level"],
            "metro": data["metro"],
            "starts_on": data["starts_on"],
            "ends_on": data["ends_on"],
            **({"draw": data["draw"]} if "draw" in data else {}),
        }

    def add_service_errors(self, error):
        names = {v: k for k, v in MONEY.items()}
        if hasattr(error, "error_dict"):
            for name, errors in error.message_dict.items():
                field = names.get(name, name)
                for text in errors:
                    self.add_error(field if field in self.fields else None, gettext(text))
        else:
            for text in error.messages:
                self.add_error(None, gettext(text))


def initial_of(pledge):
    """The form's starting values for a pledge being changed."""
    return {
        "kind": pledge.kind, "title": pledge.title, "terms": pledge.terms, "units": pledge.units,
        "face_value": None if pledge.face_value_minor is None else Decimal(pledge.face_value_minor) / 100,
        "total": None if pledge.total_minor is None else Decimal(pledge.total_minor) / 100,
        "cadence": pledge.cadence, "show_name": pledge.show_name,
        "extra_percent": pledge.extra_percent,
        "member_limit": None if pledge.member_limit_minor is None else Decimal(pledge.member_limit_minor) / 100,
        "options": "\n".join(f"{o.label}: {o.units}" for o in pledge.options.all()) if pledge.pk else "",
        "audience": pledge.audience, "level": pledge.level, "metro": pledge.metro,
        "starts_on": pledge.starts_on, "ends_on": pledge.ends_on, "draw": pledge.draw,
    }  # fmt: skip
