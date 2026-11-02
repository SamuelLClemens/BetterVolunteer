"""Admin for rewards: staff read each business's pledge and the redemptions recorded under it, and members' saved benefit choices; nothing is edited here."""

from django.contrib import admin

from .models import BenefitChoice, DonateSetting, Pledge, Redemption


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Pledge)
class PledgeAdmin(ReadOnlyAdmin):
    list_display = ("org", "category", "discount_percent", "accepted_at", "ended_at")
    list_select_related = ("org",)


@admin.register(Redemption)
class RedemptionAdmin(ReadOnlyAdmin):
    list_display = ("pledge", "discount_percent", "purchase_cents", "currency", "created_at")
    list_select_related = ("pledge__org",)


@admin.register(DonateSetting)
class DonateSettingAdmin(ReadOnlyAdmin):
    list_display = ("user", "donate_all", "updated_at")
    list_select_related = ("user",)


@admin.register(BenefitChoice)
class BenefitChoiceAdmin(ReadOnlyAdmin):
    list_display = ("user", "level", "choice", "updated_at")
    list_select_related = ("user",)
