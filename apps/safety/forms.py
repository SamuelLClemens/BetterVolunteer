"""The report form (E3a): a reason from the founder's list and an optional short plain-text note."""

from django import forms
from django.utils.translation import gettext_lazy as _

from . import config


class ReportForm(forms.Form):
    reason = forms.ChoiceField(label=_("What is wrong?"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = [("", _("Choose a reason"))] + config.reason_choices()
        self.fields["note"] = forms.CharField(
            label=_("More detail (optional)"),
            required=False,
            max_length=config.settings().note_max_length,
            widget=forms.Textarea(attrs={"rows": 3}),
        )
