"""The team page (people, roles, invitations) and the invited person's accept or decline."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from . import services
from .access import manage
from .forms import InviteForm
from .models import ROLES


def _row(rows, value):
    """One of this organization's rows by the id the form sent; anything else is a 404."""
    key = int(value) if value and value.isdigit() else 0
    return get_object_or_404(rows, pk=key)


@require_http_methods(["GET", "POST"])
@manage
def team(request, org, mine):
    can_manage = services.may_manage_team(mine.role)
    roles = services.assignable_roles(mine.role)
    form = InviteForm(roles=roles)
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "leave":
                services.remove(mine, mine)
                messages.success(request, _("You left the team."))
                return redirect("home:index")
            if not can_manage:
                raise PermissionDenied
            if action == "invite":
                form = InviteForm(request.POST, roles=roles)
                if form.is_valid():
                    services.invite(mine, form.cleaned_data["email"], form.cleaned_data["role"])
                    messages.success(
                        request,
                        _("Invitation saved. They see it when they log in with that address."),
                    )
                    return redirect("orgs:team", org=org.slug)
            elif action == "role":
                target = _row(org.memberships.all(), request.POST.get("member"))
                services.change_role(mine, target, request.POST.get("role", ""))
                messages.success(request, _("The role was changed."))
                return redirect("orgs:team", org=org.slug)
            elif action == "remove":
                services.remove(mine, _row(org.memberships.all(), request.POST.get("member")))
                messages.success(request, _("The person was removed from the team."))
                return redirect("orgs:team", org=org.slug)
            elif action == "cancel":
                services.cancel_invite(mine, _row(org.invites.all(), request.POST.get("invite")))
                messages.success(request, _("The invitation was cancelled."))
                return redirect("orgs:team", org=org.slug)
            else:
                raise PermissionDenied
        except services.RuleError as error:
            messages.error(request, str(error))
            return redirect("orgs:team", org=org.slug)
    context = {
        "org": org,
        "mine": mine,
        "form": form,
        "can_manage": can_manage,
        "rows": [
            {
                "member": member,
                "own": member.pk == mine.pk,
                "managed": can_manage and member.role in roles,
            }
            for member in org.memberships.select_related("user")
        ],
        "invites": org.invites.all() if can_manage else [],
        "roles": [(code, label) for code, label in ROLES if code in roles],
    }
    return render(request, "orgs/team.html", context)


@require_POST
@login_required
def invitation(request, pk):
    """Accept or decline an invitation sent to this person's email address."""
    invite = get_object_or_404(services.invitations_for(request.user), pk=pk)
    if request.POST.get("action") == "accept":
        services.accept(request.user, invite)
        messages.success(request, _("You joined the team."))
        return redirect("orgs:dashboard", org=invite.org.slug)
    services.decline(invite)
    messages.info(request, _("The invitation was declined."))
    return redirect("home:index")
