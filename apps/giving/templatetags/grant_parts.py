"""Template parts of free items (BZ5), drawn on the offers wall: the Claim form with its size list, and the link to the list of free items. The wall's own code never reads a pledge (rule 8); it only places these tags."""

from django import template

from apps.benefits import config as benefits

from .. import config, grant

register = template.Library()


@register.inclusion_tag("giving/_claim.html", takes_context=True)
def grant_claim(context, offer):
    """Claim for an open offer: a size list (the business's own labels) when it has sizes."""
    return {
        "offer": offer,
        "sizes": grant.sizes_left(offer),
        "csrf_token": context.get("csrf_token"),
    }


@register.inclusion_tag("giving/_link.html")
def grants_link():
    """A link to /rewards/free/ while the switch and the engine are on."""
    return {"on": config.grants_enabled() and benefits.enabled()}
