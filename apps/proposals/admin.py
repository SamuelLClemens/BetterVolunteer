"""Admin of event proposals (slice EV1): staff read proposals and reports, and restore a hidden day with one action; nothing else is edited here."""

from django.contrib import admin

from . import services
from .models import EventReport, Proposal


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "host", "proposer", "hidden", "created_at")
    list_filter = ("status", "hidden")
    actions = ("restore",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Restore the selected hidden days")
    def restore(self, request, queryset):
        for proposal in queryset.filter(hidden=True):
            services.restore(proposal)


@admin.register(EventReport)
class EventReportAdmin(admin.ModelAdmin):
    list_display = ("event", "reporter", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
