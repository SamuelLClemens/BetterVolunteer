"""The nonprofit's side: its volunteers and the endorsements its coordinators give, the reviews it may answer once, and the private ratings of its coordinators."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError

from . import endorse, services
from .forms import EndorseForm, ReplyForm
from .models import Review


def _nonprofit(org):
    """Reviews and endorsements belong to nonprofits; a business has no such pages."""
    if org.kind != "nonprofit":
        raise Http404


@require_safe
@manage
def volunteers(request, org, mine):
    """People with verified hours here, and the endorsement the signed-in team member gave each."""
    _nonprofit(org)
    given = endorse.given_by(mine)
    context = {
        "org": org,
        "rows": [(person, given.get(person.pk)) for person in endorse.volunteers_of(org)],
        "can_endorse": endorse.may_endorse(mine.role) and org.is_approved,
        "tab": "volunteers",
    }
    return render(request, "ratings/volunteers.html", context)


@require_http_methods(["GET", "POST"])
@manage
def endorse_page(request, org, mine, user_id):
    """Endorse one volunteer (or change or take back an earlier endorsement); the volunteer decides whether it is shown."""
    _nonprofit(org)
    volunteer = (
        get_user_model()
        .objects.filter(pk=user_id, hour_entries__org=org, hour_entries__status="verified")
        .first()
    )
    if volunteer is None:
        raise Http404  # only people with verified hours here
    earlier = endorse.given_by(mine).get(volunteer.pk)
    can_endorse = endorse.may_endorse(mine.role) and org.is_approved
    initial = (
        {"skills": earlier.skills, "recommendation": earlier.recommendation} if earlier else None
    )
    form = EndorseForm(request.POST or None, initial=initial)
    if request.method == "POST":
        if not can_endorse:
            raise PermissionDenied
        if request.POST.get("action") == "withdraw":
            endorse.withdraw(mine, volunteer)
            messages.success(request, _("Your endorsement is taken back."))
            return redirect("ratings:volunteers", org=org.slug)
        if form.is_valid():
            try:
                endorse.endorse(
                    mine,
                    volunteer,
                    form.cleaned_data["skills"],
                    form.cleaned_data["recommendation"],
                )
            except RuleError as error:
                form.add_error(None, str(error))
            else:
                messages.success(
                    request, _("Sent. It shows on their profile only if they accept it.")
                )
                return redirect("ratings:volunteers", org=org.slug)
    context = {
        "org": org,
        "volunteer": volunteer,
        "form": form,
        "earlier": earlier,
        "can_endorse": can_endorse,
        "tab": "volunteers",
    }
    return render(request, "ratings/endorse.html", context)


@require_safe
@manage
def feedback(request, org, mine):
    """Reviews of the nonprofit (owners and admins reply once), the public approval share, and the private ratings this role may read."""
    _nonprofit(org)
    context = {
        "org": org,
        "reviews": services.public_reviews(org),
        "approval": services.approval(org),
        "summary": services.summary(org),
        "ratings": services.team_ratings(mine),
        "can_reply": services.may_reply(mine.role),
        "can_read_ratings": services.may_read_ratings(mine.role),
        "own_only": mine.role not in ("owner", "admin"),
        "reply_form": ReplyForm(),
        "tab": "reviews",
    }
    return render(request, "ratings/feedback.html", context)


@require_POST
@manage
def reply(request, org, mine, pk):
    """Answer a review, once and in public."""
    _nonprofit(org)
    review = get_object_or_404(Review, pk=pk, org=org)
    form = ReplyForm(request.POST)
    try:
        if not form.is_valid():
            raise RuleError(_("Write your reply first."))
        services.reply(mine, review, form.cleaned_data["reply"])
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Your reply is public."))
    return redirect("ratings:feedback", org=org.slug)
