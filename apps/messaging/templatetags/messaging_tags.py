"""Template tags of messaging (slice M2): the "Send a message" link on a public profile and the "Message this nonprofit" button on nonprofit pages. Nothing is drawn while the switch is off, in the other market, or for the person's own page."""

from django import template
from django.urls import reverse

from apps.core import markets
from apps.messaging import config

register = template.Library()


def _ready(context):
    request = context.get("request")
    return request is not None and config.enabled()


@register.inclusion_tag("messaging/_link.html", takes_context=True)
def message_member(context, profile):
    """A link to write to the member behind a public profile (their country, if known, must be the visitor's market)."""
    request = context.get("request")
    show = _ready(context)
    user = profile.user
    if show:
        show = (
            request.user.pk != user.pk
            and user.is_active
            and (not user.country or user.country == markets.of(request))
        )
    return {
        "show": show,
        "url": reverse("messaging:compose", kwargs={"handle": profile.handle}) if show else "",
        "label": "member",
        "block_url": reverse("messaging:block_profile", kwargs={"handle": profile.handle})
        if show and request.user.is_authenticated
        else "",
        "next_query": context.get("next_query", ""),
    }


def _nonprofit(context, country, identifier):
    show = _ready(context) and country == markets.of(context["request"])
    url = (
        reverse("messaging:compose_nonprofit", kwargs={"country": country, "number": identifier})
        if show
        else ""
    )
    return {"show": show, "url": url, "label": "nonprofit"}


@register.inclusion_tag("messaging/_link.html", takes_context=True)
def message_listed(context, country, identifier):
    """The button on an unclaimed register entry's page."""
    return _nonprofit(context, country, identifier)


@register.inclusion_tag("messaging/_link.html", takes_context=True)
def message_org(context, org):
    """The button on a claimed nonprofit's page; its address is the organization's own, never the register number."""
    claim = (
        getattr(org, "registry_claim", None) if org.kind == "nonprofit" else None
    )  # already loaded by the page
    show = (
        claim is not None
        and org.is_approved
        and _ready(context)
        and claim.country == markets.of(context["request"])
    )
    url = reverse("messaging:compose_org", kwargs={"org": org.slug}) if show else ""
    return {"show": show, "url": url, "label": "nonprofit"}
