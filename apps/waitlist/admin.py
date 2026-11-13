"""Staff view of the waiting list: every entry with filters (door, country, language, city, status) and the counts of each step, an action that invites the selected confirmed addresses, and one that sends the confirmations that waited for room in the day's ceiling."""

from django.contrib import admin, messages
from django.db.models import Q
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse

from apps.core import launch
from apps.notify.mail import today as utc_today
from apps.notify.models import EmailDay
from apps.orgs import supply

from . import config, invites, metro_report, services
from .forms import InviteNextForm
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

    def get_urls(self):
        mine = [
            path(
                "invite-next/",
                self.admin_site.admin_view(self.invite_next),
                name="waitlist_entry_invite_next",
            ),
            path(
                "metros/",
                self.admin_site.admin_view(self.metros),
                name="waitlist_entry_metros",
            ),
        ]
        return mine + super().get_urls()

    def invite_next(self, request):
        """Invite the next N confirmed addresses, by country, city and language (L9), and show whether sign-up may open."""
        if not self.has_change_permission(request):
            return redirect("admin:index")
        form = InviteNextForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            data = form.cleaned_data
            picked = invites.pick(data["count"], data["country"], data["city"], data["language"])
            done = invites.invite_all(picked)
            messages.success(
                request,
                f"Invited {done['invited']} (asked for {data['count']}, found {len(picked)}).",
            )
            if done["waiting"]:
                messages.warning(
                    request,
                    f"{done['waiting']} still waiting: today's ceiling of {config.ceiling()} is used. Run this again tomorrow.",
                )
            if done["failed"]:
                messages.error(request, f"{done['failed']} could not be sent; see the server log.")
            return redirect(reverse("admin:waitlist_entry_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": "Invite next N",
            "form": form,
            "eligible": invites.eligible().count(),
            "gates": metro_report.gates(),
            "link_days": config.settings().invite_expires_days,
        }
        return TemplateResponse(request, "admin/waitlist/entry/invite_next.html", context)

    def metros(self, request):
        """Staff only: the metro report (SU1), counts without personal data, and each metro's gate."""
        if not self.has_change_permission(request):
            return redirect("admin:index")
        context = {
            **self.admin_site.each_context(request),
            "title": "Metro report",
            "tables": [(code, metro_report.report(code)) for code in metro_report.countries()],
            "numbers": launch.numbers(),
            "floor": supply.settings().count_floor,
            "w": supply.settings().score_weights,
            "enriched_cap": supply.settings().enriched_cap,
            "outreach_on": supply.enabled(),
            "cap": supply.settings().invites_per_day,
        }
        return TemplateResponse(request, "admin/waitlist/entry/metros.html", context)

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

    @admin.action(description="Invite selected (emails each confirmed address a one-click link)")
    def invite_selected(self, request, queryset):
        done = services.invite(queryset)
        messages.success(request, f"Invited {done['invited']}.")
        if done["skipped"]:
            messages.info(
                request,
                f"Skipped {done['skipped']}: not confirmed yet, already invited or already have an account.",
            )
        if done["waiting"]:
            messages.warning(
                request,
                f"{done['waiting']} still waiting: today's ceiling of {config.ceiling()} is used.",
            )
        if done["failed"]:
            messages.error(request, f"{done['failed']} could not be sent; see the server log.")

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
