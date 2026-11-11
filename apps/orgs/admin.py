"""Admin for organizations: review new registrations (approve, or reject with a note) and fix teams."""

from django.contrib import admin, messages
from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from . import services
from .models import (
    ClaimDocument,
    Enrichment,
    Membership,
    Organization,
    RegistryClaim,
    RemovalRequest,
    TeamInvite,
)
from .registry import services as registry


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    raw_id_fields = ("user",)


class ClaimDocumentInline(admin.TabularInline):
    """What the registrant gave the reviewer: open each as a download; the files are deleted when the claim is decided."""

    model = ClaimDocument
    extra = 0
    can_delete = False
    fields = (
        "kind",
        "original_name",
        "content_type",
        "size",
        "uploaded_by",
        "uploaded_at",
        "download",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="Document")
    def download(self, doc):
        """A link to the staff-only download (the file is never shown inline); gone once the claim is decided."""
        if not doc.stored_as:
            return f"Deleted {doc.purged_at:%Y-%m-%d}" if doc.purged_at else "—"
        return format_html('<a href="{}">Download</a>', reverse("orgs:proof_file", args=[doc.pk]))


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    """New registrations wait here: open one, check it, set Status to Approved (or Not approved with a note)."""

    list_display = (
        "name",
        "kind",
        "country",
        "city",
        "status",
        "registry_match",
        "created_at",
        "review",
    )
    list_filter = ("status", "kind", "country", "registry_claim__state")
    search_fields = ("name", "slug", "city", "registry_claim__identifier")
    fields = (
        "review", "kind", "name", "slug", "summary", "description", "country", "city", "website",
        "registry_info", "status", "status_note", "created_at", "reviewed_at", "reviewed_by",
    )  # fmt: skip
    readonly_fields = (
        "review",
        "slug",
        "registry_info",
        "created_at",
        "reviewed_at",
        "reviewed_by",
    )
    inlines = [MembershipInline, ClaimDocumentInline]
    actions = ["approve"]

    def get_queryset(self, request):
        same_number = RegistryClaim.objects.filter(
            country=OuterRef("registry_claim__country"),
            identifier=OuterRef("registry_claim__identifier"),
            org__status__in=registry.OPEN,
        ).exclude(org=OuterRef("pk"))
        return (
            super()
            .get_queryset(request)
            .select_related("registry_claim")
            .annotate(has_conflict=Exists(same_number))
        )

    @admin.display(description="Review screen")
    def review(self, org):
        """The way into the side-by-side review (L8a): the registration beside what the register says, with Approve and Not approved."""
        if not org.pk:
            return "—"
        return format_html(
            '<a href="{}">Open the review screen</a>', reverse("orgs:review", args=[org.pk])
        )

    @admin.display(description="Registry match")
    def registry_info(self, org):
        """What the registrant gave and what the register said then. A match does not prove who the registrant is."""
        claim = getattr(org, "registry_claim", None)
        if claim is None:
            return "No register number was given."
        flags = registry.flags(org, conflict=getattr(org, "has_conflict", None))
        says = claim.official_name or "(not found)"
        if claim.official_name_alt:
            says += f" / {claim.official_name_alt}"
        if claim.official_city:
            says += f", {claim.official_city}"
        lines = [
            " · ".join(str(flag) for flag in flags),
            f"{claim.country} number {claim.identifier}",
            f"Register says: {says}",
            f"Checked {claim.checked_at:%Y-%m-%d}",
        ]
        warning = "A number match does not prove the registrant represents this organization: check who they are before approving."
        return format_html(
            "{}<br><em>{}</em>",
            format_html_join(mark_safe("<br>"), "{}", ((line,) for line in lines)),  # noqa: S308
            warning,
        )

    @admin.display(description="Registry match")
    def registry_match(self, org):
        """The register's verdict at registration, with the flags a reviewer looks for first."""
        return (
            " · ".join(str(flag) for flag in registry.flags(org, conflict=org.has_conflict)) or "—"
        )

    def save_model(self, request, obj, form, change):
        if "status" in form.changed_data:
            obj.reviewed_by, obj.reviewed_at = request.user, timezone.now()
        super().save_model(request, obj, form, change)
        if "status" in form.changed_data:
            services.settled(
                obj
            )  # a decision made on the edit form deletes the proof and announces an approval too

    @admin.action(description="Approve the selected organizations")
    def approve(self, request, queryset):
        for org in queryset:
            services.review(org, "approved", request.user)
        self.message_user(request, f"{queryset.count()} approved.", messages.SUCCESS)


@admin.register(TeamInvite)
class TeamInviteAdmin(admin.ModelAdmin):
    list_display = ("email", "org", "role", "created_at")
    search_fields = ("email", "org__name")


@admin.register(Enrichment)
class EnrichmentAdmin(admin.ModelAdmin):
    """The details copied from public sources (R3). Staff may only withdraw them (`hidden`); the text is not edited here."""

    list_display = ("country", "identifier", "state", "sources", "fetched_at", "hidden")
    list_filter = ("country", "state", "hidden")
    search_fields = ("identifier", "mission", "address")
    fields = (
        "country",
        "identifier",
        "state",
        "sources",
        "mission",
        "address",
        "website",
        "images_from",
        "hidden",
    )
    readonly_fields = (
        "country",
        "identifier",
        "state",
        "sources",
        "mission",
        "address",
        "website",
        "images_from",
    )

    def has_add_permission(self, request):
        return False


@admin.register(RemovalRequest)
class RemovalRequestAdmin(admin.ModelAdmin):
    """Requests to remove the copied details of an unclaimed page. The action hides them (reversible: untick `hidden` on the Enrichment row)."""

    list_display = ("created_at", "country", "identifier", "handled")
    list_filter = ("handled", "country")
    readonly_fields = ("country", "identifier", "note", "email", "created_at")
    fields = ("created_at", "country", "identifier", "note", "email", "handled")
    actions = ["hide_imported_details"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Hide imported details of the selected pages and mark handled")
    def hide_imported_details(self, request, queryset):
        hidden = 0
        for item in queryset:
            hidden += Enrichment.objects.filter(
                country=item.country, identifier=item.identifier
            ).update(hidden=True)
        queryset.update(handled=True)
        self.message_user(request, f"{hidden} page(s) now show nothing imported.", messages.SUCCESS)
