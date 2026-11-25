"""The nonprofit's pages for RT1: what its team recorded about volunteers, rate a volunteer, raise or change a red flag, and take a record back. Every page is a 404 while the switch is off, for a business, and for anyone but an owner, admin or coordinator of an approved nonprofit."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.access import manage
from apps.orgs.services import RuleError
from apps.quests import minors
from apps.volunteers import stats

from . import config, recording, records
from .models import VolunteerRecord
from .recordforms import CategoriesForm, FlagForm

SHOWN = 100


def _team(mine):
    """A 404 unless the switch is on and the person may record for this nonprofit."""
    if not config.volunteer_ratings_enabled() or not recording.may_record(mine):
        raise Http404


def _volunteer(org, user_id):
    """The person on this nonprofit's volunteer list, or a 404 (a stranger's id looks like nothing)."""
    person = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    if person is None or minors.is_minor(person) or not records.on_roster(org, person):
        raise Http404
    return person


def _record(request, org, pk, kind=None):
    """A record of this nonprofit that the signed-in person may read, or a 404."""
    found = get_object_or_404(VolunteerRecord.objects.select_related("volunteer"), pk=pk, org=org)
    if (kind and found.kind != kind) or not records.may_read(request.user, found):
        raise Http404
    return found


@require_safe
@manage
def records_page(request, org, mine):
    """What this team recorded, with who may change it, and the volunteers it may rate or flag."""
    _team(mine)
    found = stats.roster(org)
    people = (
        get_user_model()
        .objects.filter(pk__in=found.people, is_active=True)
        .only("id", "display_name")
        .order_by("display_name", "pk")[:SHOWN]
    )
    recorded = records.of_org(org)
    ratings = {row.volunteer_id: row for row in recorded if row.kind == "rating"}
    context = {
        "org": org,
        "recorded": [(row, recording.may_change(mine, row)) for row in recorded],
        "people": [
            (person, found.people[person.pk].minutes > 0, ratings.get(person.pk))
            for person in people
            if not minors.is_minor(person)
        ],
        "tab": "records",
    }
    return render(request, "ratings/records.html", context)


@require_http_methods(["GET", "POST"])
@manage
def rate_page(request, org, mine, user_id):
    """Rate one volunteer who has verified hours here, or change this nonprofit's rating of them."""
    _team(mine)
    volunteer = _volunteer(org, user_id)
    earlier = VolunteerRecord.objects.filter(org=org, volunteer=volunteer, kind="rating").first()
    form = CategoriesForm(request.POST or None, initial=earlier.scores if earlier else None)
    if request.method == "POST" and form.is_valid():
        try:
            recording.rate(mine, volunteer, form.scores())
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Saved. The volunteer is told and can read it and answer."))
            return redirect("ratings:records", org=org.slug)
    context = {
        "org": org,
        "volunteer": volunteer,
        "form": form,
        "earlier": earlier,
        "has_hours": records.has_hours(org, volunteer),
        "locked": _locked_reason(mine, earlier),
        "legend": config.legend(),
        "needed": config.min_categories(),
        "total": len(config.category_keys()),
        "tab": "records",
    }
    return render(request, "ratings/record_rate.html", context)


def _locked_reason(mine, earlier):
    """Why an earlier record cannot be changed now (words for the page), or None."""
    if earlier is None:
        return None
    block = recording.change_block(mine, earlier)
    if block:
        return block
    if earlier.appealed_at is not None:
        return _("The volunteer asked staff to review this, so it can no longer be changed.")
    return None


@require_http_methods(["GET", "POST"])
@manage
def flag_page(request, org, mine, user_id):
    """Raise a red flag about one person on this nonprofit's volunteer list."""
    _team(mine)
    volunteer = _volunteer(org, user_id)
    form = FlagForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            recording.flag(mine, volunteer, form.cleaned_data["reason"])
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Saved. The volunteer is told and can read it and answer."))
            return redirect("ratings:records", org=org.slug)
    context = {
        "org": org,
        "volunteer": volunteer,
        "form": form,
        "months": config.flag_months(),
        "serious": config.serious_line(),
        "tab": "records",
    }
    return render(request, "ratings/record_flag.html", context)


@require_http_methods(["GET", "POST"])
@manage
def edit_flag(request, org, mine, pk):
    """Change the reason of a red flag, until the volunteer asks staff to review it."""
    _team(mine)
    record = _record(request, org, pk, kind="flag")
    form = FlagForm(request.POST or None, initial={"reason": record.reason})
    locked = _locked_reason(mine, record)
    if request.method == "POST" and locked is None and form.is_valid():
        try:
            recording.change_flag(mine, record, form.cleaned_data["reason"])
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, _("Saved. The volunteer is told."))
            return redirect("ratings:records", org=org.slug)
    context = {
        "org": org,
        "volunteer": record.volunteer,
        "form": form,
        "record": record,
        "locked": locked,
        "months": config.flag_months(),
        "serious": config.serious_line(),
        "tab": "records",
    }
    return render(request, "ratings/record_flag.html", context)


@require_POST
@manage
def withdraw_record(request, org, mine, pk):
    """Take a rating or red flag back: it is deleted."""
    _team(mine)
    record = _record(request, org, pk)
    try:
        recording.withdraw(mine, record)
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("It is taken back."))
    return redirect("ratings:records", org=org.slug)
