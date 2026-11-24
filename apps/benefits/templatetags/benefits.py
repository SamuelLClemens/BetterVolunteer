"""Template tags that put the benefit engine on other apps' pages (G4): For you on the member's Rewards page and Your offers on the business's Offers page. Both draw nothing while there is nothing to show."""

from django import template

from apps.benefits import config, inventory, wall
from apps.core import markets

register = template.Library()


def _user(context):
    user = getattr(context.get("request"), "user", None)
    return user if user is not None and user.is_authenticated else None


@register.simple_tag
def benefits_on():
    """True while the benefit engine is on: a page that said nothing can be claimed says something true instead."""
    return config.enabled()


@register.inclusion_tag("benefits/_for_you.html", takes_context=True)
def for_you(context):
    """The member's units held for them, their claimed units to show at the counter and how many offers are open. While the engine is off only claimed units show, so nothing a member claimed is lost."""
    user = _user(context)
    section = wall.for_you(user, markets.of(context["request"])) if user else None
    return {
        "section": section,
        "show": section is not None and (config.enabled() or bool(section.vouchers)),
    }


@register.inclusion_tag("benefits/_panel.html", takes_context=True)
def offers_panel(context, org):
    """Your offers on the business's Offers page: each offer with its state, List an offer and Withdraw for owners and admins."""
    user = _user(context)
    show = user is not None and config.enabled() and org.kind == "business"
    return {
        "show": show,
        "org": org,
        "rows": wall.rows(org) if show else [],
        "can_list": show and inventory.may_list(user, org),
        "approved": org.status == "approved",
    }
