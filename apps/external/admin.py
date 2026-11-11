"""Staff tools: see each feed's state, switch a source off or hide a day at once (a removal request is hidden the same day). Read-only otherwise."""

from django.contrib import admin

from .models import ExternalDay, ExternalSource


@admin.register(ExternalSource)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("org", "enabled", "last_ok_at", "last_error", "last_count", "failures")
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

    def has_add_permission(self, request):
        return False  # an organisation adds its own address; staff do not enter feeds


@admin.action(description="Hide the selected days")
def hide(modeladmin, request, queryset):
    queryset.update(status="hidden")


@admin.register(ExternalDay)
class DayAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "starts_at", "status")
    list_filter = ("status",)
    actions = [hide]
    search_fields = ("title",)
    readonly_fields = [f.name for f in ExternalDay._meta.fields if f.name != "status"]

    def has_add_permission(self, request):
        return False
