"""The old Israeli addresses on the United States site (CS3, MASTER-PLAN 6.5 step 4), behind the switch `redirects_enabled` in data/countrysplit.json (OFF). While it is on, a GET or HEAD request for an Israeli organization, volunteer day, member profile, browse page or nonprofit page answers 301 to the same path, with its query string, on the Israeli host. Nothing else redirects: not a form post, not a United States object, not a list. The decision is taken in `InstanceCountryMiddleware.process_view` (apps/core/instance.py) so the redirect runs before that middleware's own 404 for another country's objects."""

from django.conf import settings
from django.http import HttpResponsePermanentRedirect

from . import config

SAFE = ("GET", "HEAD")
DAY = (
    "events:detail",
    "events:ics",
)  # a volunteer day and its calendar file; join, leave and check-in are posts and stay
PROFILE = ("profiles:detail",)


def active():
    """True on a site that is not itself the Israeli instance, while the switch is on."""
    return config.redirects_on() and settings.BV_COUNTRY != config.settings().country


def hidden():
    """Markets this site no longer lists (the sitemap): the Israeli one while the switch is on, else none."""
    return (config.settings().country,) if active() else ()


def _visible(request, name, kwargs):
    """Only an address that would show this visitor a page: one that answers 404 today (a private profile, a nonprofit or day still waiting for approval, to someone outside its team) keeps answering as it does, so a redirect never tells anyone that a private page exists."""
    from apps.events import services as days  # noqa: PLC0415
    from apps.orgs import services as orgs  # noqa: PLC0415
    from apps.orgs.models import Organization  # noqa: PLC0415
    from apps.profiles import services as profiles  # noqa: PLC0415

    user = request.user
    if "country" in kwargs:  # the register and browse pages are public data
        return True
    if "org" in kwargs:
        org = Organization.objects.filter(slug=kwargs["org"]).first()
        return org is not None and (org.is_approved or orgs.role_of(user, org) is not None)
    if name in DAY:
        return days.find(user, kwargs["pk"]) is not None
    profile = profiles.find(kwargs["handle"])
    return profile is not None and profiles.can_view(user, profile)


def redirect_for(request):
    """The 301 for this request, or None. Needs `request.resolver_match` (it runs from process_view)."""
    match = request.resolver_match
    if match is None or request.method not in SAFE or not active():
        return None
    name, kwargs = match.view_name, match.kwargs
    if not ("country" in kwargs or "org" in kwargs or name in DAY or name in PROFILE):
        return None
    from apps.core import instance  # noqa: PLC0415  (instance imports markets; keep this module light)

    if instance._country_of(name, kwargs) != config.settings().country:
        return None
    if not _visible(request, name, kwargs):
        return None
    return HttpResponsePermanentRedirect(
        f"https://{config.settings().target_host}{request.get_full_path()}"
    )
