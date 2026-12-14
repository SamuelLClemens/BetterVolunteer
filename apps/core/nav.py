"""Navigation for each context (visitor, member, nonprofit, business) as set out in docs/SITEMAP.md; an item appears once its page exists."""

from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class NavItem:
    label: str
    url_name: str  # the contract in docs/SITEMAP.md
    icon: str  # a name in core/_icon.html
    slice: str  # the slice in docs/PLAN.md that builds the page
    show: str = "all"  # "bar": phone bottom bar only; "header": wide-screen header only
    emphasis: bool = False  # drawn as a filled pill in the header (Donate)
    # A launch gate (apps/core/launch.py): the item shows only while that gate is open.
    gate: str = ""
    # A launch gate: while it is closed this header-only item also takes a place in the phone bar.
    fills: str = ""
    # Shorter words for the phone bar, where a tab is narrow.
    short: str = ""


NAV = {
    "visitor": (
        NavItem(_("Home"), "pages:home", "home", "A1", show="bar"),
        NavItem(_("Explore"), "nearme:find", "compass", "A3", gate="days"),
        NavItem(_("Calendar"), "events:calendar", "calendar", "C4", gate="calendar"),
        NavItem(_("Perks"), "rewards:perks", "store", "G3", show="header", gate="pledges"),
        # Header only: a fifth phone tab would clip "Nonprofits" and "Businesses" at 375 px (measured in J2).
        NavItem(_("Jobs"), "jobs:list", "building-2", "J2", show="header", gate="jobs"),
        NavItem(
            _("For nonprofits"),
            "pages:nonprofits",
            "people",
            "A3",
            show="header",
            fills="days",
            short=_("Nonprofits"),
        ),
        NavItem(
            _("For businesses"),
            "pages:businesses",
            "store",
            "A3",
            show="header",
            fills="days",
            short=_("Businesses"),
        ),
        NavItem(_("Donate"), "rewards:donate", "heart", "G6", emphasis=True, gate="money"),
        NavItem(
            _("Log in"), "accounts:login", "login", "C1", show="header"
        ),  # BV-UI4: phones have Log in in the top bar
    ),
    "member": (
        NavItem(_("Home"), "home:index", "home", "C1", show="bar"),
        NavItem(_("Explore"), "nearme:find", "compass", "A3"),
        NavItem(_("Calendar"), "events:calendar", "calendar", "C4"),
        NavItem(_("Rewards"), "rewards:mine", "gift", "D2"),
        NavItem(_("Profile"), "profiles:me", "user", "C10"),
        NavItem(
            _("Donate"), "rewards:donate", "heart", "G6", show="header", emphasis=True, gate="money"
        ),
    ),
    "nonprofit": (
        NavItem(_("Dashboard"), "orgs:dashboard", "home", "C2"),
        NavItem(_("Events"), "events:manage", "calendar", "C4"),
        NavItem(_("Verify"), "hours:queue", "check", "C6"),
        NavItem(_("Volunteers"), "volunteers:list", "people", "NP2"),
        NavItem(_("Profile"), "orgs:edit", "pen", "C2"),
    ),
    "business": (
        NavItem(_("Dashboard"), "orgs:dashboard", "home", "C2"),
        NavItem(_("Offers"), "rewards:offers", "gift", "D2"),
        NavItem(_("Scan"), "rewards:scan", "scan", "D2"),
        NavItem(_("Team"), "orgs:team", "people", "C2"),
        NavItem(_("Profile"), "orgs:edit", "pen", "C2"),
    ),
}

# The member's account menu (the Log out button is added by the template). Donate benefits stays here even while the
# header's Donate is hidden: donating benefits works for members, donating money does not.
ACCOUNT_MENU = (
    NavItem(_("Notices"), "notify:list", "bell", "E4"),
    NavItem(
        _("Inbox"), "messaging:inbox", "message-circle", "M2"
    ),  # drawn only while messaging is on (the menu template)
    NavItem(_("Hours"), "hours:mine", "check", "C6"),
    NavItem(_("Reviews"), "ratings:mine", "star", "C8"),
    NavItem(_("Member card"), "levels:card", "user", "C9"),
    NavItem(_("Quests"), "quests:index", "star", "GM1"),
    NavItem(_("Perks near me"), "rewards:perks", "store", "G3"),
    NavItem(_("Jobs"), "jobs:list", "building-2", "J2", gate="jobs"),
    NavItem(_("Donate benefits"), "rewards:donate", "heart", "G6"),
    NavItem(_("People"), "social:people", "people", "C12"),
    NavItem(_("Connections"), "audience:connections", "handshake", "PV1b"),
    NavItem(_("Settings"), "accounts:settings", "pen", "C1"),
)


def context_of(request):
    """Inside an organisation's manage pages, its kind; otherwise member or visitor."""
    org = getattr(request, "org", None)  # set by the organisation's manage views (slice C2)
    if org is not None:
        return org.kind
    user = getattr(request, "user", None)
    return "member" if user is not None and user.is_authenticated else "visitor"


# The three colour themes (TR1, docs/MASTER-PLAN.md section 11), named as the tokens `--track-<name>` in
# static/css/tokens.css. A page has exactly one track, found in this order: the track its view names
# (`request.track`: the public page of an organisation), the kind of the organisation whose manage pages these
# are, the track of the door it belongs to (below), else the volunteer's, which is every visitor's and member's.
TRACKS = ("volunteer", "nonprofit", "business")
PAGE_TRACK = {
    "pages:nonprofits": "nonprofit",  # the nonprofit door, finding a nonprofit in the register and claiming it
    "orgs:find": "nonprofit",
    "orgs:browse_start": "nonprofit",
    "orgs:browse": "nonprofit",
    "orgs:listed": "nonprofit",
    "orgs:review_queue": "nonprofit",  # staff reading a claim
    "orgs:review": "nonprofit",
    "ratings:reviews": "nonprofit",  # the reviews of one nonprofit
    "pages:businesses": "business",  # the business door, its plans and the founding-partner form
    "pages:plans": "business",
    "waitlist:partner": "business",
    "card_check": "business",  # the member card checked at a business's counter
    "card_verify": "business",
}


def track_of(request):
    """The page's track, one of TRACKS: the `data-track` of its `<body>`, which tokens.css turns into its colours."""
    named = getattr(request, "track", None) or getattr(getattr(request, "org", None), "kind", None)
    if named in TRACKS:
        return named
    match = getattr(request, "resolver_match", None)
    return PAGE_TRACK.get(match.view_name if match else "", "volunteer")


def existing(items, kwargs=None):
    """(item, url) for every item whose page exists; organisation pages take the organisation's slug."""
    found = []
    for item in items:
        try:
            found.append((item, reverse(item.url_name, kwargs=kwargs)))
        except NoReverseMatch:
            continue  # its slice has not built the page yet
    return found


def items_for(context, org=None, gates=None):
    """(item, url) for the context's pages that exist and whose launch gate is open (`gates`: apps/core/launch.py)."""
    found = existing(NAV[context], {"org": org.slug} if org is not None else None)
    return [(item, url) for item, url in found if not item.gate or getattr(gates, item.gate)]


def current(path, urls):
    """The URL of the section a path belongs to: the longest match; a language root matches only itself."""
    matches = [url for url in urls if path == url or (url.count("/") > 2 and path.startswith(url))]
    return max(matches, key=len, default=None)


def next_query(request):
    """`?next=<this page>` for Log in and Join, so they return the person to the page that asked.

    On a sign-in page itself it passes along the `next` it was given instead."""
    if getattr(request, "_bv_not_found", False):  # the 404 page: its address leads nowhere
        return ""
    match = request.resolver_match
    on_sign_in = match is not None and (
        match.app_name == "accounts" or (match.url_name or "").startswith(("account_", "mfa_"))
    )
    target = request.GET.get("next", "") if on_sign_in else request.get_full_path()
    safe = url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()})
    return f"?{urlencode({'next': target})}" if target and safe else ""
