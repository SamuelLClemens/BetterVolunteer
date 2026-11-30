"""Staff page for posting limits (E3b; registered through admin.py): the add-only history of limit and free lines, and the form that adds one by account email."""

from django import forms
from django.contrib import admin, messages
from django.contrib.auth import get_user_model

from . import config, restrictions
from .models import RestrictionLine


class LimitForm(forms.ModelForm):
    """Add one line that limits or frees a member, found by account email (staff only)."""

    target = forms.CharField(label="Member's account email")
    action = forms.ChoiceField(
        label="Action", choices=[("limit", "Limit posting"), ("free", "Free posting")]
    )
    reason = forms.ChoiceField(label="Reason")

    class Meta:
        model = RestrictionLine
        fields = ["target", "action", "reason", "note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        settings = config.settings()
        self.fields["reason"].choices = [
            ("Limit because", list(settings.reasons.items())),
            ("Free again because", list(settings.restore_reasons.items())),
        ]
        if "note" in self.fields:
            self.fields["note"].widget = forms.Textarea(attrs={"rows": 2})
            self.fields["note"].help_text = "Staff only: never shown to the member."

    def clean(self):
        data = super().clean()
        email = (data.get("target") or "").strip()
        if not email:
            return data
        self.member = get_user_model().objects.filter(email__iexact=email).first()
        if self.member is None:
            self.add_error("target", "No such account.")
        return data


@admin.register(RestrictionLine)
class RestrictionLineAdmin(admin.ModelAdmin):
    """Posting limits (E3b): the add-only history; the add form limits or frees a member. Enforced only while `restrictions_enabled` in data/safety.json is true."""

    list_display = ["at", "member", "change", "reason_words", "by"]
    list_select_related = ["member", "by"]
    form = LimitForm
    shown = ["member", "restricted", "reason_words", "note", "by", "at"]

    def get_fields(self, request, obj=None):
        return self.shown if obj else ["target", "action", "reason", "note"]

    def get_readonly_fields(self, request, obj=None):
        return self.shown if obj else []

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Change")
    def change(self, obj):
        return "Limited" if obj.restricted else "Freed"

    @admin.display(description="Reason")
    def reason_words(self, obj):
        return config.label(obj.reason)

    def save_model(self, request, obj, form, change):
        try:
            line = restrictions.set_limit(
                form.member,
                form.cleaned_data["action"] == "limit",
                form.cleaned_data["reason"],
                request.user,
                form.cleaned_data["note"],
            )
        except restrictions.RestrictionError as error:
            messages.error(request, str(error))
            return
        if line is None:
            messages.info(request, "The member was already in that state; nothing was added.")
            return
        obj.__dict__.update({k: v for k, v in vars(line).items() if k != "_state"})
        obj._state.adding = False
