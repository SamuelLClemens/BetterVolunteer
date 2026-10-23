"""Admin for check-ins: staff can look them up (who, when, which checks, which flags), but nothing here can change or delete them."""

from django.contrib import admin

from .models import CheckIn


@admin.register(CheckIn)
class CheckInAdmin(admin.ModelAdmin):
    list_display = ["user", "event", "checked_in_at", "checked_out_at", "outcome", "flags"]
    list_filter = ["outcome", "in_method"]
    search_fields = ["user__email", "user__display_name", "event__title"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
