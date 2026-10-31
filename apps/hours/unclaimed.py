"""Hours at an unclaimed nonprofit (G1b): the volunteer notes them on its page, invites its coordinator, and sends them for verification once the nonprofit has joined."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.orgs.listed import unlisted
from apps.orgs.registry import listing
from apps.orgs.services import RuleError

from . import selfreport
from .forms import SelfReportForm
from .models import SelfReportedHours


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def note(request, country, number):
    """The form for one register entry, and, while nobody has claimed it, the invite for its coordinator. A claimed entry sends people to its own page; a number that is not an active entry is a 404."""
    found = listing.lookup(country, number)
    if found is None:
        raise Http404
    adapter, match = found
    state, org = listing.state(adapter.country, match.identifier)
    if org is not None:
        return redirect(org)
    here = reverse("hours:self_report", args=[adapter.country, match.identifier])
    form = SelfReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            selfreport.report(
                request.user,
                adapter.country,
                match.identifier,
                form.cleaned_data["worked_on"],
                form.cleaned_data["minutes"],
                form.cleaned_data["description"],
                form.cleaned_data["send_on_join"],
            )
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(
                request,
                _(
                    "Your hours are noted. Only you can see them, and they count once the nonprofit has joined and a coordinator verifies them."
                )
                + " "
                + (
                    _("They go to the team when it joins.")
                    if form.cleaned_data["send_on_join"]
                    else _("They stay with you until you send them.")
                ),
            )
            return redirect(here)
    page = request.build_absolute_uri(
        reverse("orgs:listed", args=[adapter.country, match.identifier])
    )
    context = {
        "form": form,
        "match": match,
        "adapter": adapter,
        "masked": adapter.mask(match.identifier),
        "waiting": state == "waiting",
        "page_url": page,
        "invite": selfreport.invite_links(match.name, page) if state == "unclaimed" else None,
        "listed_url": reverse("orgs:listed", args=[adapter.country, match.identifier]),
    }
    return unlisted(render(request, "hours/note.html", context))


@require_POST
@login_required
def send(request, pk):
    row = get_object_or_404(SelfReportedHours, pk=pk, user=request.user)
    try:
        selfreport.send(request.user, row)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            _(
                "Your hours were sent to the nonprofit. They count once a team member verifies them."
            ),
        )
    return redirect("hours:mine")


@require_POST
@login_required
def withdraw(request, pk):
    row = get_object_or_404(SelfReportedHours, pk=pk, user=request.user)
    try:
        selfreport.withdraw(request.user, row)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Your hours are withdrawn."))
    return redirect("hours:mine")
