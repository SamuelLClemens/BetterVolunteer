"""Admin for reviews: staff read the reports and hide or show a review, but cannot edit its words or delete it. Coordinator ratings and endorsements are private and have no admin page. Staff hear appeals of a nonprofit's ratings of volunteers and red flags here (RT1), and see only records whose volunteer asked for a review."""

from django import forms
from django.contrib import admin
from django.db.models import Count, Q

from apps.orgs.services import RuleError

from . import answering, config, records
from .models import Review, ReviewReport, VolunteerRecord


class ReportInline(admin.TabularInline):
    model = ReviewReport
    extra = 0
    can_delete = False
    readonly_fields = ["reporter", "reason", "note", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["org", "user", "stars", "status", "reports", "created_at"]
    list_filter = ["status", "org"]
    search_fields = ["org__name", "user__email", "user__display_name", "body"]
    inlines = [ReportInline]
    actions = ["hide", "publish"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(report_total=Count("reports"))

    @admin.display(description="reports", ordering="report_total")
    def reports(self, obj):
        return obj.report_total

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in Review._meta.fields if f.name not in ("status", "id")]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Hide the selected reviews")
    def hide(self, request, queryset):
        queryset.update(status="hidden")

    @admin.action(description="Show the selected reviews")
    def publish(self, request, queryset):
        queryset.update(status="published")


class DecisionForm(forms.ModelForm):
    """What staff type on a request for a review: keep the record or remove it, and the reason the volunteer reads."""

    class Meta:
        model = VolunteerRecord
        fields = ["decision", "decision_note"]

    def clean(self):
        data = super().clean()
        if self.instance.decision:  # already decided: nothing more is saved
            return data
        if not data.get("decision"):
            raise forms.ValidationError("Choose to keep the record or to remove it.")
        if not (data.get("decision_note") or "").strip():
            raise forms.ValidationError("Write the reason the volunteer will read.")
        return data


@admin.register(VolunteerRecord)
class VolunteerRecordAdmin(admin.ModelAdmin):
    """Appeals of ratings and red flags. Only a record whose volunteer asked for a review is listed (and nothing while the switch is off); only superusers open it; one decision, with a reason, is final; the words of the record cannot be changed and nothing is added or deleted here."""

    form = DecisionForm
    list_display = ["volunteer", "org", "kind", "what", "appealed_at", "state"]
    list_filter = ["decision", "kind"]
    search_fields = ["volunteer__display_name", "org__name"]
    fields = [
        "org",
        "volunteer",
        "kind",
        "what",
        "posted",
        "ends",
        "reply",
        "appealed_at",
        "decision",
        "decision_note",
    ]

    def get_queryset(self, request):
        if not config.volunteer_ratings_enabled():
            return VolunteerRecord.objects.none()
        return (
            super()
            .get_queryset(request)
            .filter(appealed_at__isnull=False)
            .filter(Q(kind="rating") | Q(created_at__gt=records.cutoff()))
            .select_related("org", "volunteer")
        )

    def get_readonly_fields(self, request, obj=None):
        fixed = ["org", "volunteer", "kind", "what", "posted", "ends", "reply", "appealed_at"]
        return fixed + (["decision", "decision_note"] if obj is not None and obj.decision else [])

    @admin.display(description="what")
    def what(self, obj):
        if obj.is_flag:
            return config.reason_name(obj.reason)
        marks = ", ".join(f"{config.category_name(key)} {mark}" for key, mark in obj.scores.items())
        return f"Overall {obj.overall} ({marks})"

    @admin.display(description="posted")
    def posted(self, obj):
        return obj.created_at

    @admin.display(description="a red flag disappears on")
    def ends(self, obj):
        return records.ends_on(obj) or "a rating does not end"

    @admin.display(description="state")
    def state(self, obj):
        return {"open": "Waiting for staff", "upheld": "Kept", "removed": "Removed"}.get(
            obj.appeal_state, ""
        )

    def _superuser(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_module_permission(self, request):
        return self._superuser(request)

    def has_view_permission(self, request, obj=None):
        return self._superuser(request)

    def has_change_permission(self, request, obj=None):
        return self._superuser(request)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        """The decision goes through the rule (the volunteer is told, a second decision is refused); the row is read fresh, never taken from the form."""
        fresh = VolunteerRecord.objects.get(pk=obj.pk)
        if fresh.decision:
            return
        try:
            answering.decide(
                request.user,
                fresh,
                form.cleaned_data["decision"],
                form.cleaned_data["decision_note"],
            )
        except RuleError as error:
            self.message_user(request, str(error), level="error")
