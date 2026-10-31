"""Community pages: the signed-in member's page (the switch, people met, who they follow, the invite), the POSTs behind its buttons, and the public page an invite link opens."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from . import invite, services


@require_safe
@login_required
@never_cache
def people(request):
    """The member's own page; nobody else's is ever drawn here."""

    def invite_url(code):
        return request.build_absolute_uri(reverse("social:invite", kwargs={"code": code}))

    context = {"page": services.page(request.user, invite_url), "invite_only": settings.INVITE_ONLY}
    response = render(request, "social/people.html", context)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_POST
@login_required
def optin(request):
    """Turn the switch on or off. Only the exact values "on" and "off" are accepted."""
    choice = request.POST.get("discoverable", "")
    if choice not in ("on", "off"):
        messages.error(request, _("Choose whether people you volunteered beside can find you."))
        return redirect("social:people")
    services.set_discoverable(request.user, choice == "on")
    if choice == "on":
        messages.success(request, _("Done. People you volunteered beside can now find you."))
    else:
        messages.success(
            request,
            _(
                "Done. Nobody can find you now. What you follow and hid is kept for when you turn it on."
            ),
        )
    return redirect("social:people")


def _act(request, code, action, done):
    """Run one button's rule. An unavailable person is a 404 with the same answer for every reason."""
    try:
        action(request.user, code)
    except services.Unavailable:
        raise Http404 from None
    except services.LimitReached as error:
        messages.error(request, str(error))
        return redirect("social:people")
    messages.success(request, done)
    return redirect("social:people")


@require_POST
@login_required
def follow(request, code):
    return _act(request, code, services.follow, _("You now follow them."))


@require_POST
@login_required
def unfollow(request, code):
    return _act(request, code, services.unfollow, _("You stopped following them."))


@require_POST
@login_required
def hide(request, code):
    return _act(request, code, services.hide, _("Hidden. You can show them again below."))


@require_POST
@login_required
def unhide(request, code):
    return _act(request, code, services.unhide, _("They can appear in your suggestions again."))


@require_safe
@never_cache
def invite_landing(request, code):
    """Where an invite link lands: the same page for every code, naming nobody. A real code is remembered for the sign-up that may follow in this browser."""
    invite.remember(request, code)
    response = render(request, "social/invite.html", {"invite_only": settings.INVITE_ONLY})
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
