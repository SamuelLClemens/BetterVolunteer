"""Admin for organizations: review new registrations (approve, or reject with a note) and fix teams."""

from django.contrib import admin, messages
from django.utils import timezone

from . import services
from .models import Membership, Organization, TeamInvite


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    """New registrations wait here: open one, check it, set Status to Approved (or Not approved with a note)."""

    list_display = ("name", "kind", "country", "city", "status", "created_at")
    list_filter = ("status", "kind", "country")
    search_fields = ("name", "slug", "city")
    readonly_fields = ("slug", "created_at", "reviewed_at", "reviewed_by")
    inlines = [MembershipInline]
    actions = ["approve"]

    def save_model(self, request, obj, form, change):
        if "status" in form.changed_data:
            obj.reviewed_by, obj.reviewed_at = request.user, timezone.now()
        super().save_model(request, obj, form, change)

    @admin.action(description="Approve the selected organizations")
    def approve(self, request, queryset):
        for org in queryset:
            services.review(org, "approved", request.user)
        self.message_user(request, f"{queryset.count()} approved.", messages.SUCCESS)


@admin.register(TeamInvite)
class TeamInviteAdmin(admin.ModelAdmin):
    list_display = ("email", "org", "role", "created_at")
    search_fields = ("email", "org__name")
