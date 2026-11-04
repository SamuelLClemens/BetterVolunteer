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


NAV = {
    "visitor": (
        NavItem(_("Home"), "pages:home", "home", "A1", show="bar"),
        NavItem(_("Explore"), "events:list", "compass", "A3"),
        NavItem(_("Calendar"), "events:calendar", "calendar", "C4"),
        NavItem(_("Perks"), "rewards:perks", "store", "G3", show="header"),
        NavItem(_("For nonprofits"), "pages:nonprofits", "people", "A3", show="header"),
        NavItem(_("For businesses"), "pages:businesses", "store", "A3", show="header"),
        NavItem(_("Donate"), "rewards:donate", "heart", "G6", emphasis=True),
        NavItem(_("Log in"), "accounts:login", "login", "C1"),
    ),
    "member": (
        NavItem(_("Home"), "home:index", "home", "C1", show="bar"),
        NavItem(_("Explore"), "events:list", "compass", "A3"),
        NavItem(_("Calendar"), "events:calendar", "calendar", "C4"),
        NavItem(_("Rewards"), "rewards:mine", "gift", "D2"),
        NavItem(_("Profile"), "profiles:me", "user", "C10"),
        NavItem(_("Donate"), "rewards:donate", "heart", "G6", show="header", emphasis=True),
    ),
    "nonprofit": (
        NavItem(_("Dashboard"), "orgs:dashboard", "home", "C2"),
        NavItem(_("Events"), "events:manage", "calendar", "C4"),
        NavItem(_("Verify"), "hours:queue", "check", "C6"),
        NavItem(_("Volunteers"), "ratings:volunteers", "people", "C8"),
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

# The member's account menu (the Log out button is added by the template).
ACCOUNT_MENU = (
    NavItem(_("Notices"), "notify:list", "bell", "E4"),
    NavItem(_("Hours"), "hours:mine", "check", "C6"),
    NavItem(_("Reviews"), "ratings:mine", "star", "C8"),
    NavItem(_("Member card"), "levels:card", "user", "C9"),
    NavItem(_("Perks near me"), "rewards:perks", "store", "G3"),
    NavItem(_("Donate"), "rewards:donate", "heart", "G6"),
    NavItem(_("People"), "social:people", "people", "C12"),
    NavItem(_("Settings"), "accounts:settings", "pen", "C1"),
)


def context_of(request):
    """Inside an organisation's manage pages, its kind; otherwise member or visitor."""
    org = getattr(request, "org", None)  # set by the organisation's manage views (slice C2)
    if org is not None:
        return org.kind
    user = getattr(request, "user", None)
    return "member" if user is not None and user.is_authenticated else "visitor"


def existing(items, kwargs=None):
    """(item, url) for every item whose page exists; organisation pages take the organisation's slug."""
    found = []
    for item in items:
        try:
            found.append((item, reverse(item.url_name, kwargs=kwargs)))
        except NoReverseMatch:
            continue  # its slice has not built the page yet
    return found


def items_for(context, org=None):
    return existing(NAV[context], {"org": org.slug} if org is not None else None)


def current(path, urls):
    """The URL of the section a path belongs to: the longest match; a language root matches only itself."""
    matches = [url for url in urls if path == url or (url.count("/") > 2 and path.startswith(url))]
    return max(matches, key=len, default=None)


def next_query(request):
    """`?next=<this page>` for Log in and Join, so they return the person to the page that asked.

    On a sign-in page itself it passes along the `next` it was given instead."""
    match = request.resolver_match
    on_sign_in = match is not None and (
        match.app_name == "accounts" or (match.url_name or "").startswith(("account_", "mfa_"))
    )
    target = request.GET.get("next", "") if on_sign_in else request.get_full_path()
    safe = url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()})
    return f"?{urlencode({'next': target})}" if target and safe else ""
