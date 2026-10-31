"""The log-hours form: which nonprofit (chosen by the search, so the form carries it), which day, how long (a list in steps of 15 minutes) and what you did."""

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.orgs.services import RuleError

from . import services
from .models import MAX_ENTRY_MINUTES

STEP = 15


class LogForm(forms.Form):
    """For hours on a volunteer day pass `event`: the organization and date then come from the day. Pass `org` once the search has chosen one: it travels as a hidden field."""

    org = forms.ModelChoiceField(
        label=_("Nonprofit"), queryset=None, empty_label=_("Choose a nonprofit")
    )
    worked_on = forms.DateField(
        label=_("Date"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    minutes = forms.ChoiceField(label=_("How long?"), choices=())
    description = forms.CharField(
        label=_("What did you do?"),
        required=False,
        max_length=200,
        help_text=_("A few words help the organization recognise your hours."),
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, event=None, org=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.event = event
        self.fields["org"].queryset = services.open_orgs()
        if org is not None:
            self.fields["org"].widget = forms.HiddenInput()
            self.initial["org"] = org.pk
        self.fields["worked_on"].widget.attrs["max"] = timezone.now().date().isoformat()
        self.fields["minutes"].choices = [
            (str(m), services.format_duration(m)) for m in range(STEP, MAX_ENTRY_MINUTES + 1, STEP)
        ]
        self.initial.setdefault("minutes", "60")
        if event is not None:
            del self.fields["org"]
            length = int((event.ends_at - event.starts_at).total_seconds() // 60)
            self.initial["worked_on"] = event.local_start.date()
            self.initial["minutes"] = str(max(STEP, min(length, MAX_ENTRY_MINUTES) // STEP * STEP))

    def clean_worked_on(self):
        worked_on = self.cleaned_data["worked_on"]
        try:
            services.check_date(worked_on)
        except RuleError as error:
            raise forms.ValidationError(str(error)) from error
        return worked_on

    def clean_minutes(self):
        return int(self.cleaned_data["minutes"])

    def organization(self):
        return self.event.org if self.event is not None else self.cleaned_data["org"]


class SelfReportForm(LogForm):
    """The same form for hours at a register entry nobody has claimed: the page names the nonprofit, so there is none to choose, and one tick says whether the note goes to its team once it joins."""

    send_on_join = forms.BooleanField(
        label=_("Send to the team when it joins"),
        required=False,
        initial=True,
        help_text=_(
            "When this nonprofit joins Better Volunteer, your name and these hours go once to its team to verify. Untick to keep them private until you send them yourself."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["org"]
