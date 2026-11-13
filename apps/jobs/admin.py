"""Staff tools for job openings: look one up, hide it (a 404 to everyone but staff) or show it again, and see the reports about it."""

from django.contrib import admin, messages
from django.db.models import Count

from .models import JobOpening, JobReport


class ReportInline(admin.TabularInline):
    model = JobReport
    extra = 0
    can_delete = False
    fields = ["reason", "created_at"]
    readonly_fields = ["reason", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(JobOpening)
class JobOpeningAdmin(admin.ModelAdmin):
    list_display = ["title", "org", "country", "kind", "status", "expires_on", "report_count"]
    list_filter = ["status", "country", "kind", "remote"]
    search_fields = ["title", "org__name"]
    raw_id_fields = ["org", "created_by"]
    readonly_fields = ["country", "latitude", "longitude", "posted_on"]
    inlines = [ReportInline]
    actions = ["hide", "show_again"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(reports_total=Count("reports"))

    @admin.display(description="Reports", ordering="reports_total")
    def report_count(self, row):
        return row.reports_total

    @admin.action(description="Hide the selected openings")
    def hide(self, request, queryset):
        count = queryset.update(status="hidden")
        self.message_user(request, f"{count} hidden.", messages.SUCCESS)

    @admin.action(description="Show the selected hidden openings again")
    def show_again(self, request, queryset):
        count = queryset.filter(status="hidden").update(status="open")
        self.message_user(request, f"{count} shown again.", messages.SUCCESS)
