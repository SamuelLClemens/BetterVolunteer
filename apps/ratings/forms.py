"""Forms: write a review, rate a coordinator, report a review, reply to one, and endorse a volunteer."""

from django import forms
from django.utils.translation import gettext_lazy as _

from . import config
from .models import ASPECTS, REPORT_REASONS

MARKS = [
    (1, _("1 · Poor")),
    (2, _("2 · Fair")),
    (3, _("3 · Good")),
    (4, _("4 · Very good")),
    (5, _("5 · Excellent")),
]


class ReviewForm(forms.Form):
    """Stars are required; the four aspects and the words are optional."""

    stars = forms.TypedChoiceField(
        label=_("Your rating"), choices=MARKS, coerce=int, widget=forms.RadioSelect
    )
    impact = organization = safety = coordination = None  # filled in below, one field per aspect
    body = forms.CharField(
        label=_("Your review (optional)"),
        required=False,
        max_length=1000,
        help_text=_("Say what it was like to volunteer here. Plain text only; no links."),
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, label in ASPECTS:
            self.fields[name] = forms.TypedChoiceField(
                label=label,
                required=False,
                choices=[("", _("No answer"))] + MARKS,
                coerce=int,
                empty_value=None,
            )
        self.order_fields(["stars", "body", *(name for name, _label in ASPECTS)])

    def aspects(self):
        return {name: self.cleaned_data.get(name) for name, _label in ASPECTS}

    def clean_body(self):
        body = self.cleaned_data["body"]
        if "http://" in body.lower() or "https://" in body.lower() or "www." in body.lower():
            raise forms.ValidationError(_("Reviews are plain text. Please leave out web links."))
        return body


class RatingForm(forms.Form):
    """Approve or not approve one coordinator, with a private note."""

    coordinator = forms.IntegerField(widget=forms.HiddenInput)
    approve = forms.TypedChoiceField(
        label=_("Do you approve of how this person coordinates?"),
        choices=[("1", _("I approve")), ("0", _("I do not approve"))],
        coerce=lambda value: value == "1",
        widget=forms.RadioSelect,
    )
    note = forms.CharField(
        label=_("A private note (optional)"),
        required=False,
        max_length=300,
        help_text=_(
            "Only this person and the owners and admins of the nonprofit can read it, and it is shown without your name."
        ),
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ReportForm(forms.Form):
    reason = forms.ChoiceField(label=_("What is wrong with it?"), choices=REPORT_REASONS)
    note = forms.CharField(label=_("More detail (optional)"), required=False, max_length=200)


class ReplyForm(forms.Form):
    reply = forms.CharField(
        label=_("Your public reply"),
        max_length=600,
        help_text=_("One reply per review. Everyone can read it, and you cannot change it later."),
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class EndorseForm(forms.Form):
    skills = forms.MultipleChoiceField(
        label=_("Skills"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Choose what you saw them do well."),
    )
    recommendation = forms.CharField(
        label=_("A recommendation (optional)"),
        required=False,
        max_length=600,
        help_text=_("A few honest sentences, in your own words."),
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["skills"].choices = config.skill_choices()
