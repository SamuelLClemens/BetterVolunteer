"""Pages of near-me search (slice N1): the search at /near-me/ and the team's causes page. The search is a plain GET form that works without JavaScript; it is a 404 while the switch is off, shows the visitor's market only (M1), and never receives, stores or logs a position: the browser's own position only reorders the cards inside the page."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.orgs import services as org_services
from apps.orgs.access import manage

from . import config, services
from .forms import CausesForm
from .models import OrgCause

KM_PER_MILE = 1.609344
NEAREST, NEAREST_KM = 3, 1500  # the empty state's fallback: three nonprofits, however far


def _distance(km, unit):
    """ "12 mi" or "7 km", translated."""
    if km is None:
        return ""
    if unit == "mi":
        return (
            _("%(n)d mi") % {"n": round(km / KM_PER_MILE)}
            if km >= KM_PER_MILE / 2
            else _("under 1 mi")
        )
    return _("%(n)d km") % {"n": round(km)} if km >= 0.5 else _("under 1 km")


TABS_OF = {"days": "opportunities", "nonprofits": "nonprofits", "perks": "perks"}


@require_safe
def search(request):
    """The old Near me address (FD1): answers 301 to the Find page with the query kept (`what` becomes `tab`, `place` becomes `near`, `radius` becomes `within`). A 404 while the switch is off, as before."""
    if not config.enabled():
        raise Http404
    query = request.GET.copy()
    query["tab"] = TABS_OF.get(query.pop("what", ["nonprofits"])[-1], "nonprofits")
    for old, new in (("place", "near"), ("radius", "within")):
        if old in query:
            query[new] = query.pop(old)[-1]
    return redirect(f"{reverse('nearme:find')}?{query.urlencode()}", permanent=True)


@require_http_methods(["GET", "POST"])
@manage
def causes(request, org, mine):
    """The nonprofit's team chooses up to five causes (owners and admins)."""
    if org.kind != "nonprofit":
        raise Http404
    can_edit = org_services.may_edit(mine.role)
    current = list(OrgCause.objects.filter(org=org).values_list("cause", flat=True))
    form = CausesForm(request.POST or None, initial={"causes": current})
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            try:
                services.set_causes(org, mine.role, form.cleaned_data["causes"])
            except org_services.RuleError as error:
                form.add_error("causes", str(error))
            else:
                messages.success(request, _("Your causes are saved."))
                return redirect("nearme:causes", org=org.slug)
    return render(request, "nearme/causes.html", {"org": org, "form": form, "can_edit": can_edit})
