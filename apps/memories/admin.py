"""Staff tools for the journal (JR1): the reports about the words of a shared entry (with the reported text, the only journal text staff see) and two actions on them, and the marks of days that take no photos. A member's entries and photos are private and are not in the admin at all, because Settings > Privacy tells members that our team does not see what they keep for themselves."""

from django.contrib import admin, messages

from . import moderation
from .models import EntryReport, NoPhotos


@admin.register(EntryReport)
class EntryReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "reason", "outcome", "text")
    list_filter = ("outcome", "reason")
    list_select_related = ("entry",)
    actions = ["hide_the_entry", "mark_reviewed"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    @admin.display(description="reported entry")
    def text(self, obj):
        return obj.entry.body[:300]

    @admin.action(description="Hide the reported entry", permissions=["change"])
    def hide_the_entry(self, request, queryset):
        for report in queryset.select_related("entry"):
            moderation.hide_entry(report, request.user)
        self.message_user(request, "Hidden.", messages.SUCCESS)

    @admin.action(description="Reviewed, no action", permissions=["change"])
    def mark_reviewed(self, request, queryset):
        for report in queryset:
            moderation.reviewed(report, request.user)
        self.message_user(request, "Marked reviewed.", messages.SUCCESS)


@admin.register(NoPhotos)
class NoPhotosAdmin(admin.ModelAdmin):
    list_display = ("event", "marked_at", "note")
    raw_id_fields = ("event",)
