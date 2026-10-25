"""Admin for sponsors: staff read each business's plan and the audit trail of its changes; nothing is edited here."""

from django.contrib import admin

from .models import SponsorshipChange, SponsorshipChoice


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SponsorshipChoice)
class SponsorshipChoiceAdmin(ReadOnlyAdmin):
    list_display = ("org", "plan", "chosen_at", "chosen_by")
    list_select_related = ("org", "chosen_by")


@admin.register(SponsorshipChange)
class SponsorshipChangeAdmin(ReadOnlyAdmin):
    list_display = ("org", "from_plan", "to_plan", "changed_at", "changed_by")
    list_select_related = ("org", "changed_by")
