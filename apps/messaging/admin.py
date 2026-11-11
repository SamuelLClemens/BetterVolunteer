"""Staff tools for messaging (slice M2): reports of received messages (with the reported text, the only message text staff see) and the queue for unclaimed nonprofits. Read only: nothing here is added, edited or deleted."""

from django.contrib import admin

from .models import MessageReport, QueuedMessage


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MessageReport)
class MessageReportAdmin(ReadOnly):
    list_display = ("created_at", "reason", "reporter", "sender", "text")
    list_select_related = ("reporter", "message", "message__sender")

    @admin.display(description="sender")
    def sender(self, obj):
        return obj.message.sender

    @admin.display(description="reported message")
    def text(self, obj):
        return obj.message.body[:300]


@admin.register(QueuedMessage)
class QueuedMessageAdmin(ReadOnly):
    list_display = ("created_at", "country", "org_name", "identifier", "released_at")
    list_filter = ("country",)
