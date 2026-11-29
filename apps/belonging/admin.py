"""Staff tools for this slice (SO2): the reports of chat messages with the reported text (the only chat text staff see), and three actions on them (hide the message, hide the author's sending everywhere, mark reviewed), and the number a team reports for a day (a public claim, read only). A member's recaps, kudos, follows and going choice are private (items 210, 212, 215, 216): they are not in the admin at all, because Settings > Privacy tells members that our team does not see what they keep for themselves."""

from django.contrib import admin, messages

from . import moderation
from .models import ChatReport, DayOutcome


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ChatReport)
class ChatReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "reason", "outcome", "author", "text")
    list_filter = ("outcome", "reason")
    list_select_related = ("reporter", "message", "message__author")
    actions = ["hide_the_message", "hide_the_authors_sending", "mark_reviewed"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    @admin.display(description="author")
    def author(self, obj):
        return obj.message.author

    @admin.display(description="reported message")
    def text(self, obj):
        return obj.message.body[:300]

    @admin.action(description="Hide the reported message", permissions=["change"])
    def hide_the_message(self, request, queryset):
        for report in queryset.select_related("message"):
            moderation.hide_message(report, request.user)
        self.message_user(request, "Hidden.", messages.SUCCESS)

    @admin.action(
        description="Hide the message and the author's sending everywhere", permissions=["change"]
    )
    def hide_the_authors_sending(self, request, queryset):
        for report in queryset.select_related("message", "message__author"):
            moderation.hide_author(report, request.user)
        self.message_user(request, "Hidden.", messages.SUCCESS)

    @admin.action(description="Reviewed, no action", permissions=["change"])
    def mark_reviewed(self, request, queryset):
        for report in queryset:
            moderation.reviewed(report, request.user)
        self.message_user(request, "Marked reviewed.", messages.SUCCESS)


@admin.register(DayOutcome)
class DayOutcomeAdmin(ReadOnly):
    list_display = ("recorded_at", "event", "count", "what")
    list_select_related = ("event",)
