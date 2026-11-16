"""The embeddable widget and the "Volunteer with us on Better Volunteer" badge (NP2 part 2): which nonprofit a framed page may show, what its card says, and the codes its team copies onto its own site. Off until embed_enabled in data/volunteers.json is true."""

from urllib.parse import quote

from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _

from apps.events import causes
from apps.nearme.models import OrgCause

from . import config

ENGLISH = "en"  # the codes name the English pages, so a nonprofit's own site shows one card to every reader
WIDGET_SIZE = (320, 300)
BADGE_SIZE = (240, 64)


def embeddable(org):
    """An approved nonprofit, and only while the switch is on: a business, a pending registration and a deploy with the switch off show nothing."""
    return config.settings().embed_enabled and org.kind == "nonprofit" and org.is_approved


def card(org):
    """What the widget says: the name, the city and the causes the team chose. Never a count and never a person."""
    slugs = OrgCause.objects.filter(org=org).order_by("id").values_list("cause", flat=True)
    return {
        "name": org.name,
        "city": org.city,
        "causes": [causes.label(slug) for slug in slugs if causes.valid(slug)],
    }


def snippets(origin, slug):
    """The two codes the team copies, each naming its framed page in English."""
    with translation.override(ENGLISH):
        widget = origin + reverse("volunteers:embed_widget", args=[slug])
        badge = origin + reverse("volunteers:embed_badge", args=[slug])
    return {
        "widget_url": widget,
        "badge_url": badge,
        "widget": _iframe(widget, WIDGET_SIZE),
        "badge": _iframe(badge, BADGE_SIZE),
    }


def _iframe(url, size):
    width, height = size
    return (
        f'<iframe src="{url}" title="Volunteer with us on Better Volunteer" '
        f'width="{width}" height="{height}" loading="lazy" style="border:0"></iframe>'
    )


def share_links(page_url, name):
    """The share links of the team's card: plain links to each service's own share page, carrying the nonprofit's name and its public page address only, never a member's."""
    text = f"{name}: {_('Volunteer with us on Better Volunteer')}"
    return [
        ("WhatsApp", "https://wa.me/?text=" + quote(f"{text} {page_url}")),
        ("Facebook", "https://www.facebook.com/sharer/sharer.php?u=" + quote(page_url, safe="")),
        (
            "LinkedIn",
            "https://www.linkedin.com/sharing/share-offsite/?url=" + quote(page_url, safe=""),
        ),
        (
            "X",
            "https://twitter.com/intent/tweet?text="
            + quote(text, safe="")
            + "&url="
            + quote(page_url, safe=""),
        ),
        (
            _("Email"),
            "mailto:?subject=" + quote(text, safe="") + "&body=" + quote(page_url, safe=""),
        ),
    ]
