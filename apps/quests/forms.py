"""The form that saves the causes a member follows."""

from django import forms

from apps.events import causes as cause_list


class CausesForm(forms.Form):
    causes = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["causes"].choices = cause_list.choices()
