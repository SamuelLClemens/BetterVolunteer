"""The nonprofit's volunteer list (NP2): the list with its filters, one volunteer's page with tags and a private note, and the list as a CSV. Team members only; another organisation's people look as if they do not exist."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.events import skills
from apps.hours import report as hours_report
from apps.hours import services as hours_rules
from apps.messaging import config as messaging
from apps.orgs.access import manage
from apps.orgs.services import RuleError
from apps.profiles.models import Profile
from apps.ratings import endorse

from . import config, csvfile, embed, services, stats
from .forms import VolunteerForm
from .models import VolunteerNote

WHO = ("upcoming", "missed")


def _nonprofit(org):
    if org.kind != "nonprofit":
        raise Http404


def _filters(request):
    who = request.GET.get("who", "")
    return {
        "who": who if who in WHO else "",
        "tag": request.GET.get("tag", "").strip().lower()[:30],
        "query": request.GET.get("q", "").strip()[:60],
    }


def _skills_of(used, declared, user_id):
    keys = dict.fromkeys(used.get(user_id, []) + declared.get(user_id, []))
    return [skills.label(key) for key in keys]


@require_safe
@manage
def listing(request, org, mine):
    _nonprofit(org)
    found, chosen = stats.roster(org), _filters(request)
    rows = services.everyone(org, found, **chosen)
    page = Paginator(rows, config.settings().page_size).get_page(request.GET.get("page"))
    ids = [person.user.pk for person in page]
    used, declared = stats.used_skills(org, ids, found), stats.declared_skills(ids, request.user)
    for person in page:
        person.skills = _skills_of(used, declared, person.user.pk)
    kept = {"who": chosen["who"], "tag": chosen["tag"], "q": chosen["query"]}
    context = {
        "org": org,
        "tab": "people",
        "page": page,
        "total": len(rows),
        "everyone": len(found.people),
        "tags": services.tag_counts(org, found),
        **chosen,
        "can_write": services.may_write(mine.role),
        "hours_report": hours_report.is_open() and hours_rules.may_decide(mine.role),
        "demand_on": config.settings().demand_enabled and org.kind == "nonprofit",
        "widget_on": embed.embeddable(org),
        "query_string": urlencode({k: v for k, v in kept.items() if v}),
    }
    return render(request, "volunteers/list.html", context)


@require_safe
@manage
def export(request, org, mine):
    _nonprofit(org)
    if not services.may_write(mine.role):
        raise PermissionDenied
    rows = services.everyone(org, stats.roster(org), **_filters(request))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="volunteers-{org.slug}.csv"'
    response["Cache-Control"] = "no-store"
    csvfile.write(response, rows, hours=hours_report.is_open())
    return response


def _message_url(user):
    """The existing messaging (M2) by the person's profile handle, while messaging is on and they have a profile."""
    handle = Profile.objects.filter(user=user).values_list("handle", flat=True).first()
    if not messaging.enabled() or not handle:
        return ""
    return reverse("messaging:compose", kwargs={"handle": handle})


@require_http_methods(["GET", "POST"])
@manage
def detail(request, org, mine, user_id):
    _nonprofit(org)
    found = stats.roster(org)
    if user_id not in found.people:
        raise Http404
    user = get_object_or_404(get_user_model(), pk=user_id, is_active=True)
    row = VolunteerNote.objects.filter(org=org, user=user).first()
    notes = config.settings().notes_enabled
    initial = {
        "tags": ", ".join(services.split_tags(row.tags)) if row else "",
        "note": row.note if row else "",
    }
    form = VolunteerForm(request.POST or None, initial=initial, notes=notes)
    if request.method == "POST" and form.is_valid():
        try:
            services.save(
                mine, user, found, form.cleaned_data["tags"], form.cleaned_data.get("note")
            )
        except RuleError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, _("Saved."))
            return redirect("volunteers:detail", org=org.slug, user_id=user.pk)
    counts = found.people[user.pk]
    context = {
        "org": org,
        "tab": "people",
        "person": user,
        "counts": counts,
        "share": counts.share(config.settings().reliability_min_days),
        "form": form,
        "tags": services.split_tags(row.tags) if row else [],
        "note": row.note if row and notes else "",
        "history": stats.history(org, user, found),
        "skills": _skills_of(
            stats.used_skills(org, [user.pk], found),
            stats.declared_skills([user.pk], request.user),
            user.pk,
        ),
        "can_write": services.may_write(mine.role),
        "message_url": _message_url(user),
        "can_endorse": endorse.may_endorse(mine.role) and org.is_approved and counts.minutes > 0,
    }
    return render(request, "volunteers/detail.html", context)
