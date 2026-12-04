"""Pages of the widget and the badge (NP2 part 2): the framable widget and badge of an approved nonprofit, which any site may frame, and the team's page with the codes to copy. A framed page keeps the site's strict policy (no script, no inline style); only frame-ancestors opens up, and only for these two pages."""

from functools import wraps

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.csp import csp_override
from django.views.decorators.http import require_safe

from apps.core import seo
from apps.orgs.access import manage
from apps.orgs.models import Organization

from . import embed

FRAMABLE = {**settings.SECURE_CSP, "frame-ancestors": ["*"]}


def _public(slug):
    """The nonprofit a widget or badge shows, or a 404: unknown, a business, not approved, or the switch is off."""
    nonprofit = Organization.objects.filter(slug=slug).first()
    if nonprofit is None or not embed.embeddable(nonprofit):
        raise Http404
    return nonprofit


def _framed_page(view):
    """A framed page must load on other sites, so it opts out of the site-wide Cross-Origin-Resource-Policy: same-origin."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        response = view(request, *args, **kwargs)
        response["Cross-Origin-Resource-Policy"] = "cross-origin"
        return response

    return wrapper


def _framed(request, nonprofit):
    link = seo.origin(request) + reverse("orgs:page", args=[nonprofit.slug])
    return {"card": embed.card(nonprofit), "link": link}


@require_safe
@_framed_page
@xframe_options_exempt
@csp_override(FRAMABLE)
def widget(request, org):
    """The widget: the nonprofit's card, its causes and a link to its volunteer days."""
    return render(request, "volunteers/embed/widget.html", _framed(request, _public(org)))


@require_safe
@_framed_page
@xframe_options_exempt
@csp_override(FRAMABLE)
def badge(request, org):
    """The badge: the logo and one line that links to the nonprofit's page."""
    return render(request, "volunteers/embed/badge.html", _framed(request, _public(org)))


@manage
def snippet(request, org, mine):
    """The team's page: the code of the widget and of the badge, each with a preview. The whole team reads it."""
    if not embed.embeddable(org):
        raise Http404
    page_url = seo.origin(request) + reverse("orgs:page", args=[org.slug])
    context = {
        "org": org,
        "card": embed.card(org),
        "codes": embed.snippets(seo.origin(request), org.slug),
        "share": embed.share_links(page_url, org.name),
    }
    return render(request, "volunteers/snippet.html", context)
