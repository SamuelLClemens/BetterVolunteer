"""A volunteer's own hours: totals and entries, logging hours (found by one search, by hand or for a day joined) and withdrawing waiting ones."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.checkin import recover
from apps.core import markets, paging
from apps.events.models import Event
from apps.orgs.services import RuleError

from . import automatic, find, selfreport, services
from .forms import LogForm
from .models import HourEntry

PER_PAGE = 10  # entries on one page of My hours, apart from the waiting ones


@require_safe
@login_required
@never_cache
def mine(request):
    """Totals first, then days waiting for hours, then the waiting entries (the rules keep them few), then every other entry in pages of ten, newest first (BV-REW2)."""
    mine_all = services.of_user(request.user)
    pager = paging.paginate(
        mine_all.exclude(status="pending"), request.GET.get("page"), PER_PAGE, fragment="history"
    )
    pending = list(mine_all.filter(status="pending"))
    context = {
        "totals": services.totals_for_user(request.user),
        "to_log": services.days_to_log(request.user),
        "noted": selfreport.of_user(request.user),
        "correcting": set(
            HourEntry.objects.filter(
                user=request.user, status="pending", corrects__isnull=False
            ).values_list("corrects_id", flat=True)
        ),  # verified entries with a correction waiting (H3)
        "entries": pending or pager.total,
        "pending": pending,
        "pager": pager,
        "verified": [e for e in pager.items if e.status == "verified"],
        "other": [e for e in pager.items if e.status != "verified"],
    }
    return render(request, "hours/mine.html", context)


def chosen_org(request):
    """The nonprofit that has joined and that the search chose (`?org=<slug>`) or the form carries (`org=<id>`), or None."""
    open_orgs = services.open_orgs(markets.of(request))  # M1: never the other country's
    slug, pk = request.GET.get("org"), request.POST.get("org", "")
    if slug:
        return open_orgs.filter(slug=slug).first()
    return open_orgs.filter(pk=pk).first() if pk.isdigit() else None


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def new(request):
    """Log hours. With no nonprofit chosen the page is one search (joined nonprofits and both registers); `?org=<slug>` then shows the form for one that has joined, and `?day=<id>` fixes the organization and date to a volunteer day the person joined."""
    event = None
    day = request.GET.get("day") or request.POST.get("day")
    if day:
        event = get_object_or_404(
            Event.objects.select_related("org"),
            pk=day if day.isdigit() else 0,
            signups__user=request.user,
        )
    chosen = None if event else chosen_org(request)
    recovery = (
        recover.offer(request.user, event) if event else None
    )  # a missed check-out's last reading (H4)
    initial = {"start": recovery.start, "end": recovery.end} if recovery else None
    form = LogForm(
        request.POST or None,
        event=event,
        org=chosen,
        initial=initial,
        country=markets.of(request),
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                entry = services.log(
                    request.user,
                    form.organization(),
                    form.cleaned_data["worked_on"],
                    form.cleaned_data["minutes"],
                    form.cleaned_data["description"],
                    event,
                    window=form.cleaned_data["window"],
                )
                rule = recover.settle(
                    entry
                )  # inside a clean check-in's evidence: verified by a named rule
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            if rule:
                text = _("Your hours are logged and verified: %(rule)s.")
                messages.success(request, text % {"rule": automatic.RULE_NAMES[rule]})
            else:
                messages.success(
                    request,
                    _("Your hours are logged. They count once the organization verifies them."),
                )
            return redirect("hours:mine")
    context = {"form": form, "event": event, "chosen": chosen, "recovery": recovery}
    if event is None and chosen is None:
        context.update(find.look(request.user, request.GET.get("q", ""), markets.of(request)))
    return render(request, "hours/new.html", context)


@require_POST
@login_required
def withdraw(request, pk):
    entry = get_object_or_404(HourEntry, pk=pk, user=request.user)
    try:
        services.withdraw(request.user, entry)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Your hours are withdrawn."))
    return redirect("hours:mine")
