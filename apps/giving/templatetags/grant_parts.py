"""Template parts of free items (BZ5), drawn on the offers wall: the Claim form with its size list, and the link to the list of free items, the link to the prize draws and the notice of a prize drawn for the member (BZ9). The wall's own code never reads a pledge (rule 8); it only places these tags."""

from django import template
from django.utils import timezone

from apps.benefits import config as benefits

from .. import config, grant
from ..draw_models import DrawResult

register = template.Library()


@register.inclusion_tag("giving/_claim.html", takes_context=True)
def grant_claim(context, offer):
    """Claim for an open offer: a size list (the business's own labels) when it has sizes."""
    return {
        "offer": offer,
        "sizes": grant.sizes_left(offer),
        "csrf_token": context.get("csrf_token"),
    }


@register.inclusion_tag("giving/_link.html", takes_context=True)
def grants_link(context):
    """A link to /rewards/free/ while the switch and the engine are on; with BZ9 on, a link to the prize draws and, on Rewards, the notice of a prize drawn for this member."""
    request = context.get("request")
    user = getattr(request, "user", None)
    draws_on = config.winners_enabled() and benefits.enabled()
    won = None
    if draws_on and user is not None and user.is_authenticated:
        won = (
            DrawResult.objects.filter(member=user, state="offered", expires_at__gt=timezone.now())
            .select_related("draw__pledge")
            .first()
        )
    return {
        "on": config.grants_enabled() and benefits.enabled(),
        "draws_on": draws_on,
        "won": won,
    }
