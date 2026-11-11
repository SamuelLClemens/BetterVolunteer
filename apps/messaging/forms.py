"""Forms of messaging (slice M2): the message and the report reason."""

from django import forms
from django.utils.translation import gettext_lazy as _

from . import config


class MessageForm(forms.Form):
    body = forms.CharField(
        label=_("Your message"),
        widget=forms.Textarea(attrs={"rows": 6}),
        required=False,  # emptiness is a refusal the service words itself
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["body"].max_length = None


class ReasonForm(forms.Form):
    reason = forms.ChoiceField(label=_("What is wrong?"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = [(c, _(w)) for c, w in config.settings().reasons.items()]
