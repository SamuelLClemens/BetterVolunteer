"""The volunteer's pages for RT1: what nonprofits recorded about them, an answer to each record, and a request for staff to review it. A 404 while the switch is off; every record is looked up by the signed-in person, so another person's record looks like nothing."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.orgs.services import RuleError

from . import answering, config, records
from .models import VolunteerRecord
from .recordforms import AnswerForm


def _on():
    if not config.volunteer_ratings_enabled():
        raise Http404


def _mine(request, pk):
    """One of the signed-in person's records that they may read, or a 404."""
    found = get_object_or_404(VolunteerRecord.objects.select_related("volunteer"), pk=pk)
    if found.volunteer_id != request.user.pk or not records.may_read(request.user, found):
        raise Http404
    return found


@require_safe
@login_required
@never_cache
def about_me(request):
    """Every rating and red flag a nonprofit recorded about the signed-in person, with the answer and review forms."""
    _on()
    rows = records.about(request.user)
    context = {
        "rows": rows,
        "has_rating": any(row.kind == "rating" for row in rows),
        "removed": records.removed_for(request.user),
        "legend": config.legend(),
        "reply_max": config.reply_max(),
    }
    return render(request, "ratings/about_me.html", context)


@require_POST
@login_required
def record_reply(request, pk):
    """Save, replace or clear the answer to one record."""
    _on()
    record = _mine(request, pk)
    form = AnswerForm(request.POST)
    try:
        if not form.is_valid():
            raise RuleError(
                _("Keep your answer to %(count)d characters or fewer.")
                % {"count": config.reply_max()}
            )
        answering.reply(request.user, record, form.cleaned_data["reply"])
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Your answer is saved. The nonprofit's team can read it."))
    return redirect("ratings:about_me")


@require_POST
@login_required
def record_appeal(request, pk):
    """Ask staff to review one record."""
    _on()
    record = _mine(request, pk)
    try:
        answering.appeal(request.user, record)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Staff will review it and tell you what they decide."))
    return redirect("ratings:about_me")
