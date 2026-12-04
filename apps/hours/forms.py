"""The log-hours form: which nonprofit (chosen by the search, so the form carries it), which day, Start and End in steps of 15 minutes and what you did; a note at a nonprofit that has not joined keeps a list of lengths."""

from datetime import UTC, timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.events.models import TIMEZONES
from apps.orgs.services import RuleError

from . import clock, services
from .models import MAX_ENTRY_MINUTES

STEP = clock.STEP
ZONES = dict(TIMEZONES)


class _DayForm(forms.Form):
    """The nonprofit, the date and what was done. For hours on a volunteer day pass `event`: the organization and date then come from the day. Pass `org` once the search has chosen one: it travels as a hidden field."""

    org = forms.ModelChoiceField(
        label=_("Nonprofit"), queryset=None, empty_label=_("Choose a nonprofit")
    )
    worked_on = forms.DateField(
        label=_("Date"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    description = forms.CharField(
        label=_("What did you do?"),
        required=False,
        max_length=200,
        help_text=_("A few words help the organization recognise your hours."),
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, event=None, org=None, today=None, country=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.event = event
        self.today = today  # the day the 60 days run from; an edit counts from the day the entry was written (H3)
        self.fields["org"].queryset = services.open_orgs(country)  # the visitor's country only (M1)
        if org is not None:
            self.fields["org"].widget = forms.HiddenInput()
            self.initial["org"] = org.pk
        self.fields["worked_on"].widget.attrs["max"] = timezone.now().date().isoformat()
        if event is not None:
            del self.fields["org"]
            self.initial.setdefault("worked_on", event.local_start.date())
        self.initial.setdefault(
            "worked_on", timezone.now().date()
        )  # BR1: today unless the day or an edit sets it

    def clean_worked_on(self):
        worked_on = self.cleaned_data["worked_on"]
        try:
            services.check_date(worked_on, self.today)
        except RuleError as error:
            raise forms.ValidationError(str(error)) from error
        return worked_on

    def organization(self):
        return self.event.org if self.event is not None else self.cleaned_data["org"]


def _step_down(minutes):
    return minutes // STEP * STEP


class LogForm(_DayForm):
    """Start and End are times on the nonprofit's clock; an End at or before the Start is on the next day, and the minutes the two imply (15 minutes to 12 hours) are what `clean` hands on with the `window` they came from."""

    start = forms.TypedChoiceField(label=_("Start"), choices=(), coerce=clock.parse)
    end = forms.TypedChoiceField(label=_("End"), choices=(), coerce=clock.parse)
    field_order = ["org", "worked_on", "start", "end", "description"]

    def __init__(self, *args, event=None, org=None, **kwargs):
        super().__init__(*args, event=event, org=org, **kwargs)
        for name in ("start", "end"):
            self.fields[name].choices = clock.steps()
        self.fields["end"].help_text = _(
            "An end at or before the start counts as the next day. One entry is 15 minutes to 12 hours."
        )
        here = event.org if event is not None else org
        if here is not None and clock.zone_is_known(here, event):
            zone = clock.zone_for(here, event)
            self.fields["start"].help_text = _("Times are on the nonprofit's clock (%(zone)s).") % {
                "zone": ZONES.get(zone, zone)
            }
        if event is not None:
            length = _step_down(
                min(int((event.ends_at - event.starts_at).total_seconds() // 60), MAX_ENTRY_MINUTES)
            )
            begin = event.local_start.replace(second=0, microsecond=0)
            begin -= timedelta(minutes=begin.minute % STEP)
            finish = (begin.astimezone(UTC) + timedelta(minutes=max(STEP, length))).astimezone(
                event.tz
            )  # added as time that passes, not as clock readings
            self.initial.setdefault("start", begin.strftime("%H:%M"))
            self.initial.setdefault("end", finish.strftime("%H:%M"))
        self.initial.setdefault("start", "09:00")
        self.initial.setdefault("end", "10:00")

    def clean(self):
        data = super().clean()
        worked_on, start, end = data.get("worked_on"), data.get("start"), data.get("end")
        org = self.event.org if self.event is not None else data.get("org")
        if org is None or worked_on is None or start is None or end is None:
            return data
        try:
            window = clock.window_for(worked_on, start, end, clock.zone_for(org, self.event))
        except RuleError as error:
            self.add_error("start", str(error))
        else:
            data["window"], data["minutes"] = window, window.minutes
        return data


class SelfReportForm(_DayForm):
    """The same form for hours at a register entry nobody has claimed: the page names the nonprofit, so there is none to choose, a note keeps only its length (it has no clock times to keep), and one tick says whether the note goes to its team once it joins."""

    minutes = forms.ChoiceField(label=_("How long?"), choices=())
    send_on_join = forms.BooleanField(
        label=_("Send to the team when it joins"),
        required=False,
        initial=True,
        help_text=_(
            "When this nonprofit joins Better Volunteer, your name and these hours go once to its team to verify. Untick to keep them private until you send them yourself."
        ),
    )
    field_order = ["org", "worked_on", "minutes", "description", "send_on_join"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["org"]
        self.fields["minutes"].choices = [
            (str(m), services.format_duration(m)) for m in range(STEP, MAX_ENTRY_MINUTES + 1, STEP)
        ]
        self.initial.setdefault("minutes", "60")

    def clean_minutes(self):
        return int(self.cleaned_data["minutes"])
