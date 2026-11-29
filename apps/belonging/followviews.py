"""The pages of following and of the calm list (SO2): follow or stop following a nonprofit, the member's own list of followed nonprofits with the going choice, and the calm list. Each answers 404 while its switch is off, and a nonprofit that is not an approved nonprofit looks like no page."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.core import markets
from apps.orgs.models import Organization
from apps.orgs.services import RuleError

from . import access, calm, config, follows
from .http import back, noindex


@require_POST
@login_required
@never_cache
def follow(request, org):
    if not access.may_follow(request.user):
        raise Http404
    nonprofit = follows.followable(org)
    if nonprofit is None:
        raise Http404
    try:
        follows.follow(request.user, nonprofit)
    except RuleError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(
            request,
            _("You follow %(name)s. What it shares shows in your calm list.")
            % {"name": nonprofit.name},
        )
    return back(request, nonprofit.get_absolute_url())


@require_POST
@login_required
@never_cache
def unfollow(request, org):
    if not access.may_follow(request.user):
        raise Http404
    nonprofit = get_object_or_404(Organization, slug=org)
    follows.unfollow(request.user, nonprofit)
    messages.success(request, _("You stopped following %(name)s.") % {"name": nonprofit.name})
    return back(request, nonprofit.get_absolute_url())


@login_required
@never_cache
def following(request):
    """The nonprofits the member follows, and whether connections may see they are going to a day."""
    user = request.user
    if not (access.may_follow(user) or access.may_going(user)):
        raise Http404
    context = {
        "orgs": follows.followed(user, markets.of(request)) if access.may_follow(user) else [],
        "follow_on": access.may_follow(user),
        "going_on": access.may_going(user),
        "shows_going": follows.shows_going(user),
        "calm_on": access.may_calm(user),
    }
    return noindex(render(request, "belonging/following.html", context))


@require_POST
@login_required
@never_cache
def going(request):
    """Choose whether connections who chose the same see which days you are going to."""
    if not access.may_going(request.user):
        raise Http404
    on = request.POST.get("show") == "1"
    follows.set_going(request.user, on)
    if on:
        messages.success(
            request,
            _(
                "Done. Connections who chose the same can see how many connections are going to a day."
            ),
        )
    else:
        messages.success(request, _("Done. Nobody sees which days you are going to."))
    return redirect("belonging:following")


@login_required
@never_cache
def calm_list(request):
    """The calm list: newest first, and it ends."""
    if not access.may_calm(request.user):
        raise Http404
    page = calm.build(request.user, markets.of(request))
    context = {
        "entries": page.entries,
        "capped": page.capped,
        "days": config.calm_days(),
        "follow_on": access.may_follow(request.user),
    }
    return noindex(render(request, "belonging/calm.html", context))
