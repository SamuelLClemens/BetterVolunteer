"""The demand insight page (NP2 part 2): counts of members near the nonprofit who follow its causes or hold the skills its roles need. The whole team reads it; a visitor, a volunteer, another organisation and a business never do, and the switch in data/volunteers.json keeps it off."""

from django.http import Http404
from django.shortcuts import render

from apps.orgs.access import manage

from . import config, demand


@manage
def page(request, org, mine):
    if org.kind != "nonprofit" or not config.settings().demand_enabled:
        raise Http404
    return render(request, "volunteers/demand.html", {"org": org, "insight": demand.insight(org)})
