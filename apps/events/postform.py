"""The posting forms of slice OP1: an opportunity (a dated day, a repeating one or an ongoing one, in a place or online, with an optional private address) and its roles with their skills."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone
from django.utils.timezone import make_aware
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.nearme.find import options

from . import skills
from .forms import DayForm, parse_pin
from .models import Event, Role

KINDS = [("dated", _("On a date (it can repeat)")), ("ongoing", _("Ongoing, no fixed day"))]
OPEN_DAYS = 90  # an ongoing role is offered this long unless the team says otherwise
MAX_OPEN_DAYS = 366


class OpportunityForm(DayForm):
    """The day form plus the kind of opportunity, online or in a place, and a private address."""

    kind = forms.ChoiceField(
        label=_("When"), choices=KINDS, initial="dated", widget=forms.RadioSelect, required=False
    )
    open_until = forms.DateField(
        label=_("Offered until (ongoing only)"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        help_text=_("The last date people can join an ongoing role. Leave empty for 90 days."),
    )

    good_for = forms.MultipleChoiceField(
        label=_("Good for"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Tick what suits this opportunity. People can filter the Find page by it."),
    )
    spoken = forms.MultipleChoiceField(
        label=_("Languages spoken here"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("People can filter the Find page by language."),
    )

    class Meta(DayForm.Meta):
        fields = [
            *DayForm.Meta.fields,
            "remote",
            "private_site",
            "schedule",
        ]
        labels = {
            **DayForm.Meta.labels,
            "remote": _("This is done online"),
            "private_site": _("Show the exact address only to confirmed volunteers"),
            "schedule": _("When help is needed (ongoing only)"),
        }
        help_texts = {
            **DayForm.Meta.help_texts,
            "private_site": _(
                "For a home, a shelter or any place that should not be public. The city still shows. Do not put the address in the title, the description or the venue name."
            ),
            "schedule": _("For example: weekday mornings, or two hours a week."),
        }
        widgets = {**DayForm.Meta.widgets, "schedule": forms.TextInput(attrs={"dir": "auto"})}

    def __init__(self, *args, org, **kwargs):
        super().__init__(*args, org=org, **kwargs)
        for name in ("starts_at", "ends_at", "pin", "venue_name", "address"):
            self.fields[
                name
            ].required = False  # an ongoing or online opportunity needs none of them
        self.fields["good_for"].choices = options.good_for()
        self.fields["spoken"].choices = options.languages()
        if not self.fields["good_for"].choices:
            del self.fields["good_for"]
        self.initial["good_for"] = options.unpack(self.instance.good_for)
        self.initial["spoken"] = options.unpack(self.instance.spoken)
        self.ongoing = bool(self.instance.pk and self.instance.ongoing)
        if self.instance.pk:
            del self.fields["kind"]
            if self.ongoing:
                self.initial["open_until"] = self.instance.local_end.date()
            if self.instance.remote:
                self.initial["pin"] = ""
        else:
            self.initial.setdefault("kind", "dated")
        if self.instance.pk and not self.ongoing:
            del self.fields["open_until"]

    def clean_pin(self):
        text = self.cleaned_data.get("pin") or ""
        if not text.strip():
            return None
        pin = parse_pin(text)
        if pin is None:
            raise forms.ValidationError(
                gettext("Enter two numbers like 32.0853, 34.7818 (latitude, then longitude).")
            )
        return pin

    def _place(self, data):
        """Online: no venue or pin needed. In a place: all three."""
        if data.get("remote"):
            data["pin"] = (Decimal("0.000000"), Decimal("0.000000"))
            data["venue_name"] = data.get("venue_name") or gettext("Online")
            data["address"] = data.get("address") or gettext("Online")
            data["private_site"] = False
            return
        for name in ("venue_name", "address", "pin"):
            if not data.get(name) and name not in self.errors:
                self.add_error(name, gettext("This field is required."))

    def clean(self):
        kind = "ongoing" if self.ongoing else (self.cleaned_data.get("kind") or "dated")
        if kind == "ongoing":
            data = forms.ModelForm.clean(self)
            self._ongoing_times(data)
            self._place(data)
            return data
        zone = self.cleaned_data.get("timezone")
        for name in ("starts_at", "ends_at"):
            if zone and not self.cleaned_data.get(name) and name not in self.errors:
                self.add_error(name, gettext("This field is required."))
        data = super().clean()
        self._place(data)
        return data

    def _ongoing_times(self, data):
        """An ongoing role starts when it is posted and stops at the end of its last day."""
        zone = data.get("timezone")
        if not zone:
            return
        tz = Event(timezone=zone).tz
        today = timezone.now().astimezone(tz).date()
        last = data.get("open_until") or today + timedelta(days=OPEN_DAYS)
        if last <= today:
            self.add_error("open_until", gettext("Choose a date after today."))
        elif last > today + timedelta(days=MAX_OPEN_DAYS):
            self.add_error(
                "open_until", gettext("An ongoing role can be offered for at most a year.")
            )
        else:
            data["starts_at"] = self.instance.starts_at if self.instance.pk else timezone.now()
            data["ends_at"] = make_aware(datetime.combine(last, time(23, 59)), tz)

    def day_data(self):
        data = super().day_data()
        if "kind" in self.fields:
            data["ongoing"] = self.cleaned_data.get("kind") == "ongoing"
        for name in ("open_until", "kind"):
            data.pop(name, None)
        if "good_for" in self.fields:  # only what the switches allow is kept
            data["good_for"] = options.pack(self.cleaned_data.get("good_for") or [])
        data["spoken"] = options.pack(self.cleaned_data.get("spoken") or [])
        return data


class RoleForm(forms.ModelForm):
    """One role: spots, skills (required or nice to have) and what a volunteer should know first."""

    skills_required = forms.MultipleChoiceField(
        label=_("Skills needed"), choices=[], required=False, widget=forms.CheckboxSelectMultiple
    )
    skills_nice = forms.MultipleChoiceField(
        label=_("Nice to have"), choices=[], required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Role
        fields = [
            "name",
            "spots",
            "mode",
            "min_age",
            "description",
            "training",
            "screening",
            "physical",
            "accessibility",
            "languages",
            "bring",
            "group_max",
        ]
        labels = {
            "name": _("Role"),
            "spots": _("Spots"),
            "mode": _("How people join"),
            "min_age": _("Minimum age"),
            "description": _("What this role does"),
            "training": _("Training or briefing needed"),
            "screening": _("Check the volunteer must have"),
            "physical": _("Physical demands"),
            "accessibility": _("Accessibility"),
            "languages": _("Languages spoken here"),
            "bring": _("What to bring"),
            "group_max": _("Largest group"),
        }
        help_texts = {
            "spots": _(
                "Leave empty for no limit. When a role is full, people join a waiting list."
            ),
            "min_age": _("Accounts are for adults today, so this is information for now."),
            "screening": _(
                "Shown as your requirement. We never ask for, hold or check the document."
            ),
            "physical": _("For example: stands for two hours, lifts up to 10 kg."),
            "accessibility": _("For example: step-free entrance, seating available."),
            "group_max": _("The most people one group may send. Leave empty if groups are fine."),
        }
        widgets = {
            "name": forms.TextInput(attrs={"dir": "auto"}),
            "description": forms.TextInput(attrs={"dir": "auto"}),
            "training": forms.TextInput(attrs={"dir": "auto"}),
            "physical": forms.TextInput(attrs={"dir": "auto"}),
            "accessibility": forms.TextInput(attrs={"dir": "auto"}),
            "languages": forms.TextInput(attrs={"dir": "auto"}),
            "bring": forms.TextInput(attrs={"dir": "auto"}),
        }

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("prefix", "role")
        super().__init__(*args, **kwargs)
        self.fields["skills_required"].choices = skills.choices()
        self.fields["skills_nice"].choices = skills.choices()
        if not skills.checks_enabled():
            del self.fields["screening"]
        role = self.instance
        if role.pk:
            self.initial["skills_required"] = role.required
            self.initial["skills_nice"] = role.nice

    def clean(self):
        data = super().clean()
        both = set(data.get("skills_required", [])) & set(data.get("skills_nice", []))
        if both:
            self.add_error(
                "skills_nice", gettext("A skill is either needed or nice to have, not both.")
            )
        total = len(set(data.get("skills_required", [])) | set(data.get("skills_nice", [])))
        if total > skills.max_per_role():
            self.add_error(
                "skills_nice",
                gettext("Choose at most %(count)d skills for one role.")
                % {"count": skills.max_per_role()},
            )
        return data

    def role_data(self):
        return {name: self.cleaned_data[name] for name in self.Meta.fields if name in self.fields}
