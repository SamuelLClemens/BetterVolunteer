"""Template tags that put the pledge on other apps' pages: the pledge card on a business's dashboard and the Record button on the card check page."""

from django import template

from apps.rewards import pledges, scan, wallet
from apps.rewards.catalog import base

register = template.Library()


def _user(context):
    user = getattr(context.get("request"), "user", None)
    return user if user is not None and user.is_authenticated else None


@register.inclusion_tag("rewards/_pledge_card.html", takes_context=True)
def pledge_card(context, org):
    """The business dashboard's pledge card: take it, or Scan once it is taken."""
    user = _user(context)
    pledge = pledges.current(org)
    return {
        "org": org,
        "live": pledge is not None and pledge.live,
        "can_act": user is not None and pledges.may_pledge(user, org),
        "discount": base().discount_text,
    }


@register.inclusion_tag("rewards/_scan_links.html", takes_context=True)
def scan_links(context, token):
    """After a camera scan opens the card check: a Record button for each pledged business the signed-in person works for."""
    user = _user(context)
    return {"shops": scan.shops_for(user) if user else [], "token": token}


@register.inclusion_tag("rewards/_wallet.html", takes_context=True)
def wallet_buttons(context):
    """The Add to Wallet buttons for the member card; an empty result while the switch is off."""
    return {
        "providers": [{"label": p.label, "url": wallet.url_of(p)} for p in wallet.available()],
        "csrf_token": context.get("csrf_token"),
    }
