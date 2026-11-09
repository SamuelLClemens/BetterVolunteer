"""Staff view of the waiting list: every entry with filters (door, country, language, city, status) and the counts of each step, an action that invites the selected confirmed addresses, and one that sends the confirmations that waited for room in the day's ceiling."""

from django.contrib import admin, messages
from django.db.models import Q

from apps.notify.mail import today as utc_today
from apps.notify.models import EmailDay

from . import config, services
from .models import Entry

STATES = {
    "confirmed": Q(confirmed_at__isnull=False),
    "waiting": Q(confirm_sent_at__isnull=False, confirmed_at__isnull=True),
    "not_sent": Q(confirm_sent_at__isnull=True, confirmed_at__isnull=True),
    "invited": Q(invited_at__isnull=False),
    "joined": Q(joined_at__isnull=False),
}


class StatusFilter(admin.SimpleListFilter):
    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return [
            ("confirmed", "Confirmed"),
            ("waiting", "Email sent, not confirmed"),
            ("not_sent", "Email not sent yet (over the ceiling)"),
            ("invited", "Invited"),
            ("joined", "Joined (has an account)"),
        ]

    def queryset(self, request, queryset):
        return queryset.filter(STATES[self.value()]) if self.value() in STATES else queryset


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = [
        "email",
        "door",
        "org_name",
        "category",
        "country",
        "language",
        "city",
        "state",
        "created_at",
    ]
    list_filter = ["door", "category", "country", "language", "city", StatusFilter]
    search_fields = ["email", "city", "org_name", "org_number"]
    date_hierarchy = "created_at"
    actions = ["invite_selected", "send_confirmations"]
    readonly_fields = [field.name for field in Entry._meta.fields]
    change_list_template = "admin/waitlist/entry/change_list.html"

    def has_add_permission(self, request):
        return False  # an entry needs the person's own consent; staff cannot add one

    @admin.display(description="State")
    def state(self, entry):
        if entry.joined_at:
            return "joined"
        if entry.invited_at:
            return "invited"
        if entry.confirmed_at:
            return "confirmed"
        return "email sent" if entry.confirm_sent_at else "not sent yet"

    def changelist_view(self, request, extra_context=None):
        row = EmailDay.objects.filter(day=utc_today()).first()
        extra = {
            "counts": services.counts(),
            "emails_today": row.sent if row else 0,
            "ceiling": config.ceiling(),
            **(extra_context or {}),
        }
        return super().changelist_view(request, extra_context=extra)

    @admin.action(
        description="Invite selected (adds the confirmed addresses to the invitation list)"
    )
    def invite_selected(self, request, queryset):
        done = services.invite(queryset)
        messages.success(request, f"Invited {done['invited']}.")
        skipped = [
            f"{done[key]} {words}"
            for key, words in (
                ("already", "already invited"),
                ("unconfirmed", "not confirmed yet"),
                ("joined", "already have an account"),
            )
            if done[key]
        ]
        if skipped:
            messages.info(request, "Skipped: " + ", ".join(skipped) + ".")

    @admin.action(description="Send the confirmations that are waiting (within the day's ceiling)")
    def send_confirmations(self, request, queryset):
        sent, waiting, failed = services.send_pending(queryset)
        messages.success(request, f"Sent {sent} confirmation email(s).")
        if waiting:
            messages.warning(
                request,
                f"{waiting} still waiting: today's ceiling of {config.ceiling()} is used. Run this again tomorrow.",
            )
        if failed:
            messages.error(request, f"{failed} could not be sent; see the server log.")
