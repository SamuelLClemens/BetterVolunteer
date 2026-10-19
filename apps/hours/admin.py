"""Admin for hours: staff can look entries up with their audit trail, but nothing here can change or delete them."""

from django.contrib import admin

from .models import HourAudit, HourEntry


class TrailInline(admin.TabularInline):
    model = HourAudit
    extra = 0
    can_delete = False
    readonly_fields = ["actor", "action", "note", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(HourEntry)
class HourEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "org", "worked_on", "minutes", "status", "decided_by", "decided_at"]
    list_filter = ["status", "source", "org"]
    search_fields = ["user__email", "user__display_name", "org__name"]
    inlines = [TrailInline]

    def has_add_permission(self, request):
        return False  # entries go through the rules in services.py, so the audit trail stays whole

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
