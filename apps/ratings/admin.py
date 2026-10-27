"""Admin for reviews: staff read the reports and hide or show a review, but cannot edit its words or delete it. Coordinator ratings and endorsements are private and have no admin page."""

from django.contrib import admin
from django.db.models import Count

from .models import Review, ReviewReport


class ReportInline(admin.TabularInline):
    model = ReviewReport
    extra = 0
    can_delete = False
    readonly_fields = ["reporter", "reason", "note", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["org", "user", "stars", "status", "reports", "created_at"]
    list_filter = ["status", "org"]
    search_fields = ["org__name", "user__email", "user__display_name", "body"]
    inlines = [ReportInline]
    actions = ["hide", "publish"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(report_total=Count("reports"))

    @admin.display(description="reports", ordering="report_total")
    def reports(self, obj):
        return obj.report_total

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in Review._meta.fields if f.name not in ("status", "id")]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Hide the selected reviews")
    def hide(self, request, queryset):
        queryset.update(status="hidden")

    @admin.action(description="Show the selected reviews")
    def publish(self, request, queryset):
        queryset.update(status="published")
