"""Admin for giving pledges (BZ4): staff read each pledge and its log and approve or decline the ones waiting for them. Only superusers decide; the log is read-only and a pledge is never edited here."""

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError

from . import services
from .models import Donation, GivingPledge, PledgeLine


class LineInline(admin.TabularInline):
    model = PledgeLine
    extra = 0
    can_delete = False
    readonly_fields = ("kind", "actor", "day", "note")

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(GivingPledge)
class GivingPledgeAdmin(admin.ModelAdmin):
    list_display = (
        "title", "organization", "kind", "cadence", "show_name", "audience", "level", "state",
        "received", "created_at",
    )  # fmt: skip
    list_filter = ("state", "kind", "country")
    search_fields = ("title", "organization__name")
    list_select_related = ("organization",)
    inlines = [LineInline]
    actions = ("approve_selected", "decline_selected", "mark_received")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(boolean=True, description="Received outside the site")
    def received(self, obj):
        return services.received(obj) if obj.kind == "donation" else None

    @admin.action(
        permissions=["approve"],
        description="Mark the selected approved donation pledges received outside the site",
    )
    def mark_received(self, request, queryset):
        if not self.has_approve_permission(request):
            raise PermissionDenied
        count = 0
        for pledge in queryset.filter(kind="donation", state="approved"):
            try:
                services.mark_paid(request.user, pledge, "Received outside the site.")
                count += 1
            except (PermissionDenied, ValidationError) as error:
                self.message_user(request, f"{pledge}: {error}", messages.WARNING)
        self.message_user(request, f"Marked received: {count}")

    def has_approve_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def _decide(self, request, queryset, decide, done):
        if not self.has_approve_permission(request):
            raise PermissionDenied
        count = 0
        for pledge in queryset.filter(state="pending").select_related("organization"):
            try:
                decide(request.user, pledge)
                count += 1
            except (PermissionDenied, ValidationError) as error:
                self.message_user(request, f"{pledge}: {error}", messages.WARNING)
        self.message_user(request, f"{done}: {count}")

    @admin.action(
        permissions=["approve"], description="Approve the selected pledges that wait for staff"
    )
    def approve_selected(self, request, queryset):
        self._decide(request, queryset, services.approve, "Approved")

    @admin.action(
        permissions=["approve"], description="Decline the selected pledges that wait for staff"
    )
    def decline_selected(self, request, queryset):
        self._decide(
            request,
            queryset,
            lambda staff, pledge: services.reject(staff, pledge, "Declined by staff in the admin."),
            "Declined",
        )


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    """Staff read donation records (BZ8b scaffold); nothing is added, changed or deleted here."""

    list_display = ("created_at", "country", "payment", "receipt_wording")
    list_filter = ("country", "receipt_wording")
    list_select_related = ("payment",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
