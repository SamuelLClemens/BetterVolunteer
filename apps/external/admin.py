"""Staff tools: see each feed's state, switch a source off or hide a day at once (a removal request is hidden the same day). Read-only otherwise."""

from django.contrib import admin
from django.db.models import Count, Q

from .models import ExternalDay, ExternalSource


@admin.register(ExternalSource)
class SourceAdmin(admin.ModelAdmin):
    list_display = (
        "display_name",
        "enabled",
        "active_days",
        "last_ok_at",
        "last_error",
        "last_count",
        "failures",
    )
    list_filter = ("enabled", "last_error")
    readonly_fields = (
        "org",
        "url",
        "added_by",
        "last_try_at",
        "last_ok_at",
        "last_error",
        "last_count",
        "failures",
    )
    search_fields = ("org__name",)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(_active=Count("days", filter=Q(days__status="active")))
        )

    @admin.display(description="Active days", ordering="_active")
    def active_days(self, obj):
        """OF4: how many days this source lists now (staff compare it with the last read's count)."""
        return obj._active

    def has_add_permission(self, request):
        return False  # an organisation adds its own address; staff do not enter feeds


@admin.action(description="Hide the selected days")
def hide(modeladmin, request, queryset):
    queryset.update(status="hidden")


@admin.register(ExternalDay)
class DayAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "starts_at", "status", "report_count")
    list_filter = ("status",)
    ordering = ("-report_count", "starts_at")
    actions = [hide]
    search_fields = ("title",)
    readonly_fields = [f.name for f in ExternalDay._meta.fields if f.name != "status"]

    def has_add_permission(self, request):
        return False
