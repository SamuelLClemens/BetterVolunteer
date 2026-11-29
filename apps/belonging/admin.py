"""Staff tools for this slice (SO2): the reports of chat messages with the reported text (the only chat text staff see), and three actions on them (hide the message, hide the author's sending everywhere, mark reviewed). Everything else is shown read only: nothing here is added, edited or deleted."""

from django.contrib import admin, messages

from . import moderation
from .models import ChatReport, DayOutcome, Kudos, OrgFollow, Recap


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


@admin.register(Recap)
class RecapAdmin(ReadOnly):
    list_display = ("checked_out_at", "event", "shared_with")
    list_select_related = ("event",)


@admin.register(DayOutcome)
class DayOutcomeAdmin(ReadOnly):
    list_display = ("recorded_at", "event", "count", "what")
    list_select_related = ("event",)


@admin.register(Kudos)
class KudosAdmin(ReadOnly):
    list_display = ("created_at", "event", "kind")
    list_select_related = ("event",)


@admin.register(OrgFollow)
class OrgFollowAdmin(ReadOnly):
    list_display = ("created_at", "org")
    list_select_related = ("org",)
