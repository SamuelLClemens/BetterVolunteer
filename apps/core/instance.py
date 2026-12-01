"""Instance mode, the door (slice CS1, docs/MASTER-PLAN.md 6.1): while BV_COUNTRY names this deploy's country, an address that names an object of another country answers 404, as if it did not exist. Lists, search, the sitemap and messages already follow `markets.of`; this closes the direct links. The map from a URL name to the object it names is ROUTES, and apps/core/tests/test_cs1_instance.py proves every country-bearing model is covered."""

from django.http import Http404

from apps.countrysplit import redirects as split

from . import bridge, markets, mirror

EVENT = (
    "events:detail",
    "events:join",
    "events:leave",
    "events:ics",
    "checkin:in",
    "checkin:out",
    "checkin:consent",
    "checkin:reading",
    "volunteers:wait",  # NP2: the waiting list of a day and the one-tap "I cannot come" page name a day too
    "volunteers:unwait",
    "volunteers:cannot",
)
JOB = ("jobs:detail", "jobs:report")
OFFER = (
    "benefits:claim",
    "benefits:donate",
)  # G4, G6: an offer belongs to a business of one country
SAVED = ("nearme:find_open", "nearme:find_stop")  # a saved Find search (FD1), named by its token
MESSAGE = ("messaging:detail", "messaging:report", "messaging:block")
HANDLE = ("profiles:detail", "safety:report_profile", "messaging:compose")
PEOPLE = (
    "social:follow",
    "social:unfollow",
    "social:hide",
    "social:unhide",
    "social:invite",
)


def _event_of_token(token):
    from apps.checkin import rotating  # noqa: PLC0415

    return rotating.event_pk(token)


def _country_of(view_name, kwargs):
    """The country of the object this address names, or "" when it names none (or one that does not exist: the view answers that itself)."""
    from apps.accounts.models import User  # noqa: PLC0415
    from apps.benefits.models import Offer  # noqa: PLC0415
    from apps.events.models import Event  # noqa: PLC0415
    from apps.jobs.models import JobOpening  # noqa: PLC0415
    from apps.messaging.models import Message  # noqa: PLC0415
    from apps.orgs.models import Organization  # noqa: PLC0415

    def first(rows):
        return next(iter(rows), "") or ""

    if "country" in kwargs:  # the register and nonprofit addresses carry the country itself
        return kwargs["country"]
    if "org" in kwargs:
        return first(
            Organization.objects.filter(slug=kwargs["org"]).values_list("country", flat=True)
        )
    if view_name in EVENT:
        return first(Event.objects.filter(pk=kwargs["pk"]).values_list("country", flat=True))
    if view_name == "checkin:qr":
        pk = _event_of_token(kwargs["token"])
        return first(Event.objects.filter(pk=pk).values_list("country", flat=True)) if pk else ""
    if view_name in SAVED:
        from apps.nearme.models import SavedSearch  # noqa: PLC0415

        return first(
            SavedSearch.objects.filter(token=kwargs["token"]).values_list("country", flat=True)
        )
    if view_name in JOB:
        return first(JobOpening.objects.filter(pk=kwargs["pk"]).values_list("country", flat=True))
    if view_name in OFFER:
        return first(
            Offer.objects.filter(pk=kwargs["pk"]).values_list("business__country", flat=True)
        )
    if view_name in MESSAGE:
        return first(Message.objects.filter(pk=kwargs["pk"]).values_list("market", flat=True))
    if view_name in HANDLE:
        rows = User.objects.filter(member_profile__handle=kwargs["handle"].lower())
        return first(rows.values_list("country", flat=True))
    if view_name in PEOPLE:
        rows = User.objects.filter(social_preference__code=kwargs["code"])
        return first(rows.values_list("country", flat=True))
    return ""


class InstanceCountryMiddleware:
    """404 for another country's objects while this deploy is one country's instance. Does nothing while BV_COUNTRY is unset."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if bridge.door_only() and markets.COOKIE in request.COOKIES:
            # Package E: with the switch gone nothing reads the market cookie; a kept one is deleted.
            response.delete_cookie(markets.COOKIE, samesite="Lax")
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        moved = split.redirect_for(
            request
        )  # CS3: an old Israeli address goes to the Israeli site while that switch is on
        if moved is not None:
            return moved
        blocked = markets.others()
        if not blocked:
            return None
        match = request.resolver_match
        country = _country_of(match.view_name, view_kwargs) if match is not None else ""
        if country in blocked:
            # Package E: the other country's nonprofit, day or profile goes to that country's site while the mirror switch is on.
            forwarded = mirror.forward(request, match.view_name, view_kwargs, country)
            if forwarded is not None:
                return forwarded
            raise Http404
        if (
            request.GET.get("country") in blocked
        ):  # a link that asks for the other country's form or list
            raise Http404
        return None
