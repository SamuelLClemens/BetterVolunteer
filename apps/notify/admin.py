"""Staff view of the day's notice email count against the ceiling and Resend Free's limit; read only."""

from django.contrib import admin

from .limits import limits
from .models import EmailDay


@admin.register(EmailDay)
class EmailDayAdmin(admin.ModelAdmin):
    """Each UTC day's notice emails: sent, skipped over the ceiling and refused, beside the ceiling and the limit Resend Free allows in all (shared with the Mekong project; sign-in emails are not counted here)."""

    list_display = ("day", "sent", "ceiling", "left", "skipped", "failed", "resend_limit")
    ordering = ("-day",)

    @admin.display(description="Project ceiling")
    def ceiling(self, obj):
        return limits().emails_per_day

    @admin.display(description="Left today")
    def left(self, obj):
        return max(limits().emails_per_day - obj.sent, 0)

    @admin.display(description="Resend Free a day, both projects")
    def resend_limit(self, obj):
        return limits().resend_per_day

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
