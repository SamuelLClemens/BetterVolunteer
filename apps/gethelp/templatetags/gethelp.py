"""Template tags that put Get help where people look (slice NP3): the services section of a nonprofit's public page, the team's link on its dashboard and the Get help link in the footer. Each draws nothing while its switch is off."""

from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

from apps.core import markets

from .. import config, public, services
from ..models import HelpService

register = template.Library()


def _market(context):
    request = context.get("request")
    return markets.of(request) if request is not None else None


@register.simple_tag
def help_styles(org):
    """The stylesheet of the services section, in the head of a nonprofit's page, only while services can show there (no query)."""
    if not services.listable(org):
        return ""
    return format_html('<link rel="stylesheet" href="{}">', static("gethelp/gethelp.css"))


@register.inclusion_tag("gethelp/_services.html", takes_context=True)
def services_section(context, org):
    """The services a nonprofit lists, with a link to the search while the search is on in the visitor's country."""
    shown = public.listings(org)
    market = _market(context)
    link = ""
    if shown and market and config.settings().search_for(market):
        link = reverse("gethelp:search")
    return {"listings": shown, "org": org, "search_url": link}


@register.inclusion_tag("gethelp/_dash_link.html")
def help_link(org):
    """The team's link to its services page, with how many are listed."""
    if not services.listable(org):
        return {"url": "", "count": 0}
    return {
        "url": reverse("gethelp:manage", args=[org.slug]),
        "count": HelpService.objects.filter(org=org).count(),
    }


@register.inclusion_tag("gethelp/_footer_link.html", takes_context=True)
def footer_link(context):
    """The Get help item of the footer, while the search answers in the visitor's country."""
    market = _market(context)
    on = bool(market) and config.settings().search_for(market)
    return {"url": reverse("gethelp:search") if on else ""}
