"""Admin for sponsors: staff read each business's plan and its change log; staff manage Sponsor creatives and read the aggregate counts, ad-free memberships and payment records (nothing about a person's visits is kept)."""

from django import forms
from django.contrib import admin

from apps.events import causes
from apps.orgs import metros
from apps.quests import config as quests

from .models import (
    AdFreeMembership,
    Payment,
    Sponsor,
    SponsorDay,
    SponsoredItem,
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


def quest_choices():
    """Every quest of data/quests.json by id; `SponsoredItem.clean` then checks the id exists in the business's country."""
    now = quests.settings()
    found = {item["id"]: item["label"] for item in (*now.seasonal, *now.skills)}
    return [("", "---------")] + [(key, f"{key}: {label}") for key, label in found.items()]


class SponsoredItemForm(forms.ModelForm):
    quest = forms.ChoiceField(required=False, choices=())  # only for a quest; ignored for a day
    metro = forms.ChoiceField(required=False, choices=())  # only for a community goal

    class Meta:
        model = SponsoredItem
        fields = [
            "business",
            "kind",
            "event",
            "quest",
            "metro",
            "starts_on",
            "ends_on",
            "host_agreed",
            "active",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quest"].choices = quest_choices()
        self.fields["metro"].choices = [("", "---------")] + [
            (metro.id, f"{metro.name} ({metro.country})") for metro in metros.all_metros()
        ]


@admin.register(SponsoredItem)
class SponsoredItemAdmin(admin.ModelAdmin):
    """Staff record the days and quests a business sponsors after the owner agreed the terms outside the site. No price is entered or kept; a sponsor shows only while `active`, inside its dates, and (for a day) once the nonprofit agreed."""

    form = SponsoredItemForm
    list_display = (
        "business",
        "kind",
        "sponsors_what",
        "starts_on",
        "ends_on",
        "host_agreed",
        "active",
    )
    list_filter = ("kind", "active", "host_agreed")
    list_select_related = ("business", "event")
    raw_id_fields = ("business", "event")
    search_fields = ("business__name", "event__title", "quest", "metro")

    @admin.display(description="Sponsors")
    def sponsors_what(self, obj):
        return obj.target_name

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
