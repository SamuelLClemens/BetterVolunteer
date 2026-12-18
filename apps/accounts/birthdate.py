"""The date-of-birth field of sign-up (slice BVA-16): three labelled boxes (day, month, year) that a phone offers its own saved birthday for, checked against the age rule. The date is never echoed into an error text, a log or an address."""

from datetime import date

from django import forms
from django.utils.translation import gettext_lazy as _

from . import age

PARTS = (("day", 2), ("month", 2), ("year", 4))


class BirthDateWidget(forms.MultiWidget):
    """Day, month and year as three number boxes in one fieldset, with the browser's `bday-*` autocomplete tokens."""

    template_name = "accounts/widgets/birth_date.html"
    use_fieldset = True

    def __init__(self, attrs=None):
        boxes = [
            forms.TextInput(
                attrs={
                    "inputmode": "numeric",
                    "pattern": "[0-9]*",
                    "maxlength": size,
                    "autocomplete": f"bday-{part}",
                    "size": size,
                }
            )
            for part, size in PARTS
        ]
        super().__init__(boxes, attrs)

    def decompress(self, value):
        if isinstance(value, date):
            return [value.day, value.month, value.year]
        if isinstance(value, (list, tuple)):
            return list(value)
        return [None, None, None]

    def value_from_datadict(self, data, files, name):
        return [data.get(f"{name}_{part}", "").strip() for part, _size in PARTS]

    def id_for_label(self, id_):
        return f"{id_}_day"  # the group's own label points at the first box

    def get_context(self, name, value, attrs):
        ctx = super().get_context(name, value, attrs)
        labels = (_("Day"), _("Month"), _("Year"))
        for sub, label, (part, _size) in zip(
            ctx["widget"]["subwidgets"], labels, PARTS, strict=True
        ):
            sub["name"] = f"{name}_{part}"
            sub["label"] = label
            sub["attrs"] = {**sub["attrs"], "id": f"id_{name}_{part}"}
            if (
                attrs and attrs.get("aria-invalid") and attrs.get("id")
            ):  # the group's errors, by the id _fields.html gives them
                sub["attrs"]["aria-describedby"] = f"{attrs['id']}_error"
        return ctx


class BirthDateField(forms.MultiValueField):
    """A real date in the past, whose age may join (`age.py` decides the limit)."""

    widget = BirthDateWidget
    default_error_messages = {
        "required": _("Enter your date of birth."),
        "invalid": _("Enter a real date: the day, the month and a four digit year."),
        "future": _("A date of birth cannot be in the future."),
        "too_young": _("Better Volunteer is for people aged 18 and over."),
    }

    def __init__(self, **kwargs):
        fields = [forms.CharField(required=False) for _part in PARTS]
        super().__init__(fields=fields, require_all_fields=False, **kwargs)

    def compress(self, data_list):
        if not data_list or not any(data_list):
            if self.required:
                raise forms.ValidationError(self.error_messages["required"], code="required")
            return None
        day, month, year = data_list
        if not (day.isdecimal() and month.isdecimal() and year.isdecimal() and len(year) == 4):
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        try:
            born = date(int(year), int(month), int(day))
        except ValueError:  # 31 February, month 13, year 0
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid") from None
        why = age.problem(born, age.today_here())
        if why == "implausible":
            why = "invalid"
        if why == "too_young" and age.teens_enabled():
            raise forms.ValidationError(
                _("Better Volunteer is for people aged %(min)s and over."),
                code=why,
                params={"min": age.min_age()},
            )
        if why:
            raise forms.ValidationError(self.error_messages[why], code=why)
        return born
