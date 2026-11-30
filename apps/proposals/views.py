"""The pages of event proposals (slice EV1). Every page answers 404 while the switch is off. A proposal is seen by its proposer and its host team only; another organisation's rows look as if they do not exist."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.events import services as event_services
from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import config, rules, services, texts
from .forms import ProposalForm
from .models import Proposal


def switched(view):
    """404 for everyone while the switch is off."""

    def wrapper(request, *args, **kwargs):
        if not config.enabled():
            raise Http404
        return view(request, *args, **kwargs)

    wrapper.__name__ = view.__name__
    return wrapper


@login_required
@switched
@never_cache
def propose(request):
    user = request.user
    business = rules.businesses_of(user).first()
    initial = {"country": getattr(settings, "BV_COUNTRY", "") or "US"}
    form = ProposalForm(request.POST or None, user=user, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.submit(
                user,
                form.cleaned_data["host"],
                form.day_data(),
                form.cleaned_data["typed_name"],
                business=form.cleaned_data["business"],
            )
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Your proposal was sent to the nonprofit."))
            return redirect("proposals:mine")
    return render(
        request,
        "proposals/propose.html",
        {
            "form": form,
            "has_business": business is not None,
            "host_title": texts.HOST_TITLE,
            "host_body": texts.HOST_BODY,
        },
    )


@require_safe
@login_required
@switched
@never_cache
def mine(request):
    rows = Proposal.objects.filter(proposer=request.user).select_related("host", "event")
    return render(request, "proposals/mine.html", {"rows": rows})


@require_POST
@login_required
@switched
def withdraw(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk, proposer=request.user)
    try:
        services.withdraw(request.user, proposal)
    except RuleError as error:
        messages.error(request, str(error))
    return redirect("proposals:mine")


@require_safe
@manage
@switched
def queue(request, org, mine):
    if org.kind != "nonprofit":
        raise Http404
    waiting, answered = services.queue(org)
    return render(
        request,
        "proposals/queue.html",
        {
            "org": org,
            "waiting": waiting,
            "answered": answered,
            "can_answer": event_services.may_run_days(mine.role),
        },
    )


@require_POST
@manage
@switched
def decide(request, org, mine, pk):
    proposal = get_object_or_404(Proposal, pk=pk, host=org)
    try:
        services.decide(mine, proposal, request.POST.get("action") == "accept")
    except RuleError as error:
        messages.error(request, str(error))
    return redirect("proposals:queue", org=org.slug)


def _day(request, pk):
    day = event_services.find(request.user, pk)
    if day is None or not config.enabled():
        raise Http404
    return day


@require_POST
@login_required
@switched
def accept_risk(request, pk):
    day = _day(request, pk)
    try:
        services.accept_risk(request.user, day)
        event_services.join(request.user, day)
        messages.success(request, _("You are signed up."))
    except RuleError as error:
        messages.error(request, str(error))
    return redirect(day.get_absolute_url())


@require_POST
@login_required
@switched
def report(request, pk):
    day = _day(request, pk)
    try:
        services.report(request.user, day, request.POST.get("note", ""))
        messages.success(request, _("Thank you. This day is hidden while staff look at it."))
    except RuleError as error:
        messages.error(request, str(error))
    return redirect("pages:home")
