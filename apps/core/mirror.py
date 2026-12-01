"""Mirror forwarding (package E, docs/map-door-design.md section 4), behind `mirror_enabled` in data/bridge.json (OFF): on a one-country site, a GET or HEAD for the other country's nonprofit, day or profile answers 302 to the same path and query on that country's own host, where it used to answer 404. The host comes only from the static table (bridge.host), never from the request; the path is the request's own; an address that would not show this visitor a page keeps its 404, so forwarding never tells anyone that a private page exists. Called from InstanceCountryMiddleware.process_view once the object's country is known."""

from django.http import HttpResponseRedirect

from apps.countrysplit import redirects as split

from . import bridge, markets

SAFE = ("GET", "HEAD")
FORWARD = (
    "orgs:page",  # a nonprofit's or business's page, named by its slug
    "orgs:listed",  # a register nonprofit page, /nonprofits/<cc>/<number>/
    "orgs:browse",  # a country's register list, /nonprofits/<cc>/browse/
    "events:detail",  # a volunteer day
    "events:ics",  # its calendar file
    "profiles:detail",  # a member's public profile
)


def forward(request, view_name, kwargs, country):
    """The 302 to `country`'s own site for this request, or None (the caller then answers 404)."""
    if not bridge.mirror_on() or request.method not in SAFE or view_name not in FORWARD:
        return None
    if country not in markets.others():
        return None
    if not split._visible(request, view_name, kwargs):
        return None
    own = (request.get_host(), bridge.host(markets.instance()))
    target = bridge.address(country, request.get_full_path(), own_hosts=own)
    return HttpResponseRedirect(target) if target else None
