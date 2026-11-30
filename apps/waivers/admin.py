"""Read-only admin of waivers (slice C14): staff look at versions and acceptances; nothing is edited here."""

from django.contrib import admin

from .models import Acceptance, Waiver


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Waiver)
class WaiverAdmin(ReadOnly):
    list_display = ("org", "number", "title", "created_at")


@admin.register(Acceptance)
class AcceptanceAdmin(ReadOnly):
    list_display = ("waiver", "full_name", "typed_date", "accepted_at")
