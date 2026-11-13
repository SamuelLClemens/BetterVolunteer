"""Admin for sponsors: staff read each business's plan and its change log; staff manage Sponsor creatives and read the aggregate counts, ad-free memberships and payment records (nothing about a person's visits is kept)."""

from django import forms
from django.contrib import admin

from apps.events import causes

from .models import (
    AdFreeMembership,
    Payment,
    Sponsor,
    SponsorDay,
    SponsorshipChange,
    SponsorshipChoice,
)


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SponsorshipChoice)
class SponsorshipChoiceAdmin(ReadOnlyAdmin):
    list_display = ("org", "plan", "chosen_at", "chosen_by")
    list_select_related = ("org", "chosen_by")


@admin.register(SponsorshipChange)
class SponsorshipChangeAdmin(ReadOnlyAdmin):
    list_display = ("org", "from_plan", "to_plan", "changed_at", "changed_by")
    list_select_related = ("org", "changed_by")


class SponsorForm(forms.ModelForm):
    class Meta:
        model = Sponsor
        fields = [
            "name",
            "headline",
            "line",
            "url",
            "market",
            "causes",
            "on_home",
            "on_calendar",
            "on_nonprofit",
            "starts_on",
            "ends_on",
            "active",
        ]

    def clean_causes(self):
        slugs = [slug.strip() for slug in self.cleaned_data["causes"].split(",") if slug.strip()]
        unknown = [slug for slug in slugs if not causes.valid(slug)]
        if unknown:
            raise forms.ValidationError(f"Unknown cause: {', '.join(unknown)}")
        return ",".join(dict.fromkeys(slugs))

    def clean(self):
        data = super().clean()
        starts, ends = data.get("starts_on"), data.get("ends_on")
        if starts and ends and ends < starts:
            raise forms.ValidationError("The end date is before the start date.")
        if data.get("active") and not any(
            data.get(f"on_{key}") for key in ("home", "calendar", "nonprofit")
        ):
            raise forms.ValidationError(
                "Choose at least one placement before making the sponsor active."
            )
        return data


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    form = SponsorForm
    list_display = ("name", "headline", "market", "starts_on", "ends_on", "active")
    list_filter = ("active", "market")
    search_fields = ("name", "headline")
    fieldsets = (
        (None, {"fields": ("name", "headline", "line", "url", "active")}),
        (
            "Where and when",
            {
                "fields": (
                    "market",
                    "causes",
                    "on_home",
                    "on_calendar",
                    "on_nonprofit",
                    "starts_on",
                    "ends_on",
                )
            },
        ),
    )


@admin.register(SponsorDay)
class SponsorDayAdmin(ReadOnlyAdmin):
    list_display = ("sponsor", "placement", "day", "shown")
    list_select_related = ("sponsor",)


@admin.register(AdFreeMembership)
class AdFreeMembershipAdmin(ReadOnlyAdmin):
    list_display = ("user", "started_at", "ended_at")
    list_select_related = ("user",)


@admin.register(Payment)
class PaymentAdmin(ReadOnlyAdmin):
    list_display = ("kind", "amount", "currency", "status", "provider", "created_at", "paid_at")
    list_filter = ("kind", "status")
