"""Forms of RT1: rate a volunteer by category, choose a red-flag reason, and answer a record. A record holds no free text: the only words a person types here are the volunteer's own answer."""

from django import forms
from django.utils.translation import gettext_lazy as _

from . import config


class CategoriesForm(forms.Form):
    """One select for each category: a mark from 1 to 5, or Not applicable. The page shows what each star means above it."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        stars = [(str(number), f"{number} · {name}") for number, name, _words in config.legend()]
        for key, name, about in config.categories():
            self.fields[key] = forms.TypedChoiceField(
                label=name,
                help_text=about,
                required=False,
                choices=[("", _("Not applicable"))] + stars,
                coerce=int,
                empty_value=None,
            )

    def scores(self):
        """{category key: mark or None} for every category."""
        return {key: self.cleaned_data.get(key) for key in config.category_keys()}


class FlagForm(forms.Form):
    """The reason of a red flag, chosen from the fixed list in its four groups."""

    reason = forms.ChoiceField(label=_("Reason"), choices=())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = [("", _("Choose a reason")), *config.reason_groups()]


class AnswerForm(forms.Form):
    """The volunteer's answer to a record; leaving it empty clears an earlier answer."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reply"] = forms.CharField(
            required=False, max_length=config.reply_max(), widget=forms.Textarea(attrs={"rows": 4})
        )
