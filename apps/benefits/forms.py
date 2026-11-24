"""The business's offer form (G4): the fields of `inventory.create`, with the first, last and use-by days read as whole days on the business's own clock (an offer runs to the end of its last day). What the rules refuse comes back next to the field it names."""

from datetime import datetime, time, timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.levels.ladder import all_levels
from apps.orgs import metros
from apps.rewards import perkdata

from . import inventory
from .models import KINDS
from .wall import clock

RENAMED = {"starts_at": "starts_on", "ends_at": "ends_on", "use_by": "use_by_on"}


def _day_input():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class OfferForm(forms.Form):
    kind = forms.ChoiceField(label=_("What kind of offer is it?"), choices=KINDS)
    title = forms.CharField(
        label=_("Title"),
        max_length=inventory.TITLE_MAX,
        help_text=_("What a member reads first, for example: Free coffee and a pastry."),
    )
    units = forms.IntegerField(
        label=_("How many units do you give?"),
        min_value=1,
        help_text=_(
            "One unit goes to one member. Units are released a little each day, so they last the whole time."
        ),
    )
    value_per_unit = forms.DecimalField(
        label=_("Value of one unit"),
        min_value=0,
        max_digits=10,
        decimal_places=2,
        help_text=_("What one unit is worth to a member, in your currency."),
    )
    metro = forms.ChoiceField(label=_("Where is it for?"), required=False, choices=[])
    min_level = forms.TypedChoiceField(label=_("Who may claim it?"), coerce=int, choices=[])
    categories = forms.MultipleChoiceField(
        label=_("What do you sell?"),
        required=False,
        choices=[],
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Members who claimed offers like this one see it earlier."),
    )
    starts_on = forms.DateField(label=_("First day"), widget=_day_input())
    ends_on = forms.DateField(
        label=_("Last day"),
        widget=_day_input(),
        help_text=_("The offer ends at the end of this day."),
    )
    use_by_on = forms.DateField(
        label=_("Use by"),
        required=False,
        widget=_day_input(),
        help_text=_(
            "The last day a member can use a unit they claimed. Leave it empty to use the last day of the offer."
        ),
    )
    per_member_limit = forms.IntegerField(
        label=_("Most units for one member"), min_value=1, initial=1
    )
    terms = forms.CharField(
        label=_("Terms"),
        max_length=inventory.TERMS_MAX,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=_(
            "Shown with every unit: what is included, what is not, and how to use it. Members see this exactly as you write it."
        ),
    )

    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.zone = clock(business)
        today = timezone.now().astimezone(self.zone).date()
        self.initial.setdefault("starts_on", today)
        self.initial.setdefault("ends_on", today + timedelta(days=30))
        self.fields["metro"].choices = [
            ("", gettext("Anywhere in the country")),
            *((m.id, m.name) for m in metros.for_country(business.country)),
        ]
        self.fields["min_level"].choices = [
            (0, gettext("Every Active member")),
            *(
                (
                    level.number,
                    gettext("Level %(number)s (%(fruit)s) and up")
                    % {"number": level.number, "fruit": level.fruit_name},
                )
                for level in all_levels()
            ),
        ]
        self.fields["categories"].choices = perkdata.categories()

    def _start_of(self, day):
        return datetime.combine(day, time.min, tzinfo=self.zone)

    def offer_fields(self):
        """The cleaned form as `inventory.create` takes it: the last day and the use-by day run to the end of that day."""
        data = self.cleaned_data
        after = timedelta(days=1)
        return {
            "kind": data["kind"],
            "title": data["title"].strip(),
            "terms": data["terms"].strip(),
            "units": data["units"],
            "value_per_unit": data["value_per_unit"],
            "metro": data["metro"],
            "min_level": data["min_level"],
            "categories": data["categories"],
            "starts_at": self._start_of(data["starts_on"]),
            "ends_at": self._start_of(data["ends_on"] + after),
            "use_by": self._start_of((data["use_by_on"] or data["ends_on"]) + after),
            "per_member_limit": data["per_member_limit"],
        }

    def add_service_errors(self, error):
        """Show what the rules refused next to the field it names; anything that names no field goes on top."""
        if hasattr(error, "error_dict"):
            for name, errors in error.message_dict.items():
                field = RENAMED.get(name, name)
                for text in errors:
                    self.add_error(field if field in self.fields else None, text)
        else:
            for text in error.messages:
                self.add_error(None, text)
