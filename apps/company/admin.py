"""Admin for company volunteering (slice BZ2): staff check each work email domain a business claims before colleagues can join by it. Only the claims are shown here: a colleague's place on a team and their choice are never listed, so staff cannot browse who works where."""

from django.contrib import admin

from .models import WorkDomain


@admin.register(WorkDomain)
class WorkDomainAdmin(admin.ModelAdmin):
    """A claim holds a domain and a business. Tick Checked after looking at the business (its website, its owner) and deciding the domain is really its own."""

    list_display = ("domain", "business", "checked", "created_at")
    list_filter = ("checked",)
    list_select_related = ("business",)
    raw_id_fields = ("business",)
    search_fields = ("domain", "business__name")
    readonly_fields = ("created_at",)
    actions = ["mark_checked", "mark_unchecked"]

    @admin.action(description="Mark the selected domains as checked")
    def mark_checked(self, request, queryset):
        done = queryset.update(checked=True)
        self.message_user(request, f"Checked: {done}")

    @admin.action(description="Mark the selected domains as not checked")
    def mark_unchecked(self, request, queryset):
        done = queryset.update(checked=False)
        self.message_user(request, f"Not checked: {done}")
