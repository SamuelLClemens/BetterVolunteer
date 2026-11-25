"""The crew pages (slice SO1): a member's crews and the form that starts one, one crew's private page, joining by an invitation link, and leaving, removing a member and replacing the link. Every page answers 404 while the switch is off, and a crew page answers 404 to anyone who is not in the crew, so a crew's existence is not told."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.orgs.services import RuleError

from . import config, pagedata, rules


def _on():
    if not config.crews_enabled():
        raise Http404


def _crew_or_404(request, pk):
    _on()
    crew = rules.find_for(request.user, pk)
    if crew is None:
        raise Http404
    return crew


def noindex(response):
    """A page that carries an invitation secret is never indexed."""
    response["X-Robots-Tag"] = "noindex"
    return response


@login_required
@never_cache
def mine(request):
    """The member's crews, and the form that starts one."""
    _on()
    context = {
        "crews": rules.mine(request.user),
        "max_crews": config.max_crews(),
        "min_size": config.min_size(),
        "max_size": config.max_size(),
        "name_max": config.name_max(),
    }
    return render(request, "crews/mine.html", context)


@require_POST
@login_required
@never_cache
def new(request):
    """Start a crew; the person is its first member."""
    _on()
    try:
        crew = rules.create(request.user, request.POST.get("name"))
    except RuleError as problem:
        messages.error(request, str(problem))
        return redirect("crews:mine")
    messages.success(
        request, _("Your crew is ready. Send its invitation link to the people you want in it.")
    )
    return redirect("crews:page", pk=crew.pk)


@login_required
@never_cache
def page(request, pk):
    """One crew: members, level, invitation link and days. Only its members see it."""
    crew = _crew_or_404(request, pk)
    return noindex(render(request, "crews/page.html", pagedata.context(request, crew)))


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def join(request, token):
    """The page an invitation link opens: it names the crew and how many are in it; pressing the button joins."""
    _on()
    crew = rules.by_token(token)
    if crew is None:
        problem = _("This invitation link does not work. Ask the crew for a new one.")
        return noindex(render(request, "crews/join.html", {"error": problem}, status=404))
    if rules.find_for(request.user, crew.pk) is not None:
        return redirect("crews:page", pk=crew.pk)
    error = ""
    if request.method == "POST":
        try:
            rules.join(request.user, token)
        except RuleError as problem:
            error = str(problem)
        else:
            messages.success(request, _("You joined the crew."))
            return redirect("crews:page", pk=crew.pk)
    context = {"crew": crew, "size": crew.members.count(), "max_size": config.max_size()}
    return noindex(render(request, "crews/join.html", {**context, "error": error}))


@require_POST
@login_required
@never_cache
def leave(request, pk):
    crew = _crew_or_404(request, pk)
    rules.leave(request.user, crew)
    messages.success(request, _("You left the crew."))
    return redirect("crews:mine")


@require_POST
@login_required
@never_cache
def replace_link(request, pk):
    crew = _crew_or_404(request, pk)
    try:
        rules.replace_link(request.user, crew)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("The old link no longer works. Send the new one."))
    return redirect("crews:page", pk=crew.pk)


@require_POST
@login_required
@never_cache
def remove(request, pk, user):
    crew = _crew_or_404(request, pk)
    try:
        rules.remove(request.user, crew, user)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("The member was taken out of the crew."))
    return redirect("crews:page", pk=crew.pk)
