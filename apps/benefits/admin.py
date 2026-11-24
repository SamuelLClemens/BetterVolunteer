"""Admin for the benefit engine: staff read offers, held units and the ledger, and approve or decline the offers waiting for them (G4a); superusers make a nonprofit a referral partner (G6) and read nominations without the member. The ledger is read-only."""

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.translation import gettext_lazy as _

from . import inventory
from .models import LedgerEntry, Nomination, Offer, ReferralPartner, Reservation


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Offer)
class OfferAdmin(ReadOnly):
    list_display = (
        "title",
        "business",
        "kind",
        "state",
        "units",
        "stock",
        "pool",
        "held",
        "claimed",
        "redeemed",
        "returned",
        "starts_at",
        "ends_at",
    )
    list_filter = ("state", "kind")
    search_fields = ("title", "business__name")
    list_select_related = ("business",)
    actions = ("approve_selected", "decline_selected")

    def has_approve_permission(self, request):
        """Only superusers decide an offer. Django offers every action to anyone who can open the list unless the action names a permission, so a staff user who may only view offers would otherwise approve them."""
        return request.user.is_active and request.user.is_superuser

    def _decide(self, request, queryset, decide, done):
        if not self.has_approve_permission(request):
            raise PermissionDenied  # also when an action method is called without the admin's own filter
        count = 0
        for offer in queryset.filter(state="pending").select_related("business"):
            try:
                decide(request.user, offer)
                count += 1
            except (PermissionDenied, ValidationError) as error:
                self.message_user(request, f"{offer}: {error}", messages.WARNING)
        self.message_user(request, f"{done}: {count}")

    @admin.action(
        permissions=["approve"], description=_("Approve the selected offers that wait for staff")
    )
    def approve_selected(self, request, queryset):
        self._decide(request, queryset, inventory.approve, "Approved")

    @admin.action(
        permissions=["approve"], description=_("Decline the selected offers that wait for staff")
    )
    def decline_selected(self, request, queryset):
        def decline(staff, offer):
            inventory.reject(staff, offer, "Declined by staff in the admin.")

        self._decide(request, queryset, decline, "Declined")


@admin.register(Reservation)
class ReservationAdmin(ReadOnly):
    list_display = (
        "offer",
        "member",
        "state",
        "held_at",
        "expires_at",
        "claimed_at",
        "finished_at",
    )
    list_filter = ("state",)
    list_select_related = ("offer", "member")


@admin.register(LedgerEntry)
class LedgerEntryAdmin(ReadOnly):
    list_display = ("at", "offer", "kind", "source", "target", "units", "value", "currency", "day")
    list_filter = ("kind",)
    list_select_related = ("offer",)


@admin.register(ReferralPartner)
class ReferralPartnerAdmin(admin.ModelAdmin):
    """Only superusers make a nonprofit a referral partner or end the role (legal items 159 to 162): its owners and admins may then nominate members for the Community Pool."""

    list_display = ("org", "since", "ended_at")
    list_select_related = ("org",)
    raw_id_fields = ("org",)
    fields = ("org", "since", "ended_at")

    def _super(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return self._super(request)

    def has_change_permission(self, request, obj=None):
        return self._super(request)

    def has_delete_permission(self, request, obj=None):
        return False  # end the role instead, so the nominations made through it stay explainable

    def save_model(self, request, obj, form, change):
        if not change:
            obj.granted_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Nomination)
class NominationAdmin(ReadOnly):
    """Staff see that nominations exist, from which partner and until when. The member is left out on purpose: staff have no need to know who a nonprofit nominated, and no reason is stored."""

    list_display = ("partner", "state", "expires_at")
    list_filter = ("state",)
    list_select_related = ("partner",)
    fields = ("partner", "state", "expires_at")
