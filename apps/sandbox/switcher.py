"""The master key in the sandbox banner: who you are now, and a one-tap switch to any test person (volunteer, nonprofit, business, staff), a signed-out visitor, the tools and the admin, from every page."""

from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from . import signing
from .named import NAMED
from .people import BY_KEY, PEOPLE

TITLE = "Test site: made-up people"
GROUPS = (
    ("Volunteers", lambda p: not p.staff and p.start == "member"),
    ("Nonprofits", lambda p: not p.staff and p.start == "nonprofit"),
    ("Businesses", lambda p: not p.staff and p.start == "business"),
    ("Staff (all access, opens the admin)", lambda p: p.staff),
)


def people():
    """The test people, then the supporting people the test list names, each once."""
    seen, found = set(), []
    for person in [*PEOPLE, *(BY_KEY[key] for key in NAMED)]:
        if person.key not in seen:
            seen.add(person.key)
            found.append(person)
    return found


def _you(user):
    if not getattr(user, "is_authenticated", False):
        return mark_safe(
            "You are: <b>a signed-out visitor</b>"
        )  # fixed text, nothing from a request
    person = next((p for p in people() if p.email == user.email), None)
    if person is None:
        return format_html("You are: <b>{}</b>", user.display_name or "a member")
    return format_html("You are: <b>{}</b> ({})", person.name, person.label)


def _link(person):
    url = reverse("sandbox:link", kwargs={"token": signing.token(person.key)})
    return (url, person.name, person.label)


def _group(title, members):
    items = format_html_join(
        "", '<li><a href="{}">{} <span class="sb-switch-role">{}</span></a></li>', members
    )
    return format_html(
        '<p class="sb-switch-group">{}</p><ul class="sb-switch-list">{}</ul>', title, items
    )


def _tools(user):
    tools = [
        (reverse("sandbox:sign_out"), "Be a signed-out visitor"),
        (reverse("sandbox:index"), "All people and private links"),
        (reverse("sandbox:outbox"), "Outbox"),
        (reverse("sandbox:clock"), "Clock"),
        (reverse("sandbox:reset"), "Reset"),
    ]
    if getattr(user, "is_staff", False):
        tools.append((reverse("admin:index"), "Admin"))
    items = format_html_join("", '<li><a href="{}">{}</a></li>', tools)
    return format_html(
        '<p class="sb-switch-group">Tools</p><ul class="sb-switch-tools">{}</ul>', items
    )


def bar(request):
    """The banner's inner HTML: the title, who you are, and the Switch panel (no script; a details element opens it)."""
    try:
        everyone = people()
        groups = format_html_join(
            "",
            "{}",
            (
                (_group(title, [_link(p) for p in everyone if belongs(p)]),)
                for title, belongs in GROUPS
            ),
        )
        tools = _tools(getattr(request, "user", None))
    except NoReverseMatch:  # the sandbox addresses are not in this map: the plain banner only
        return format_html('<span class="sb-switch-title">{}</span>', TITLE)
    return format_html(
        '<span class="sb-switch-title">{}</span> <span class="sb-switch-you">{}</span>'
        '<details class="sb-switch"><summary>Switch person</summary>'
        '<div class="sb-switch-panel">{}{}</div></details>',
        TITLE,
        _you(getattr(request, "user", None)),
        groups,
        tools,
    )
