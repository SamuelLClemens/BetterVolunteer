"""Template tags that put the benefit engine on other apps' pages: For you on the member's Rewards page and Your offers on the business's Offers page (G4); the donor's counts, a nomination waiting for the member and the partner's link (G6). Each draws nothing while there is nothing to show."""

from django import template

from apps.benefits import config, inventory, pool, referral, wall
from apps.core import markets

register = template.Library()


def _user(context):
    user = getattr(context.get("request"), "user", None)
    return user if user is not None and user.is_authenticated else None


@register.simple_tag
def benefits_on():
    """True while the benefit engine is on: a page that said nothing can be claimed says something true instead."""
    return config.enabled()


@register.simple_tag
def vouchers_are_on():
    """True while the voucher pages are on: the Scan page points a cashier to the redeem page only then."""
    return config.vouchers_enabled()


@register.inclusion_tag("benefits/_for_you.html", takes_context=True)
def for_you(context):
    """The member's units held for them, their claimed units to show at the counter and how many offers are open. While the engine is off only claimed units show, so nothing a member claimed is lost."""
    user = _user(context)
    section = wall.for_you(user, markets.of(context["request"])) if user else None
    return {
        "section": section,
        "show": section is not None and (config.enabled() or bool(section.vouchers)),
        "pool_on": config.pool_enabled(),
        "vouchers_on": config.vouchers_enabled(),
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
        "vouchers_on": config.vouchers_enabled(),
    }


@register.simple_tag
def pool_is_on():
    """True while donating and the Community Pool are on."""
    return config.pool_enabled()


@register.inclusion_tag("benefits/_donations.html", takes_context=True)
def donations(context):
    """The donor's counts: units waiting in the Community Pool, given to a member, helped a member, went back to the business."""
    user = _user(context)
    summary = pool.donations(user) if user is not None and config.pool_enabled() else None
    return {"d": summary, "show": summary is not None and summary.total > 0}


@register.inclusion_tag("benefits/_nominations.html", takes_context=True)
def nominations(context):
    """The nominations waiting for the member's answer, and the ones they accepted."""
    user = _user(context)
    on = user is not None and config.pool_enabled()
    waiting = referral.waiting_for(user) if on else []
    active = referral.active_for(user) if on else []
    return {"waiting": waiting, "active": active, "show": bool(waiting or active)}


@register.inclusion_tag("benefits/_referral_link.html", takes_context=True)
def referral_link(context, org):
    """The link to the nomination page, for an owner or admin of a referral partner."""
    user = _user(context)
    return {"org": org, "show": user is not None and referral.may_nominate(user, org)}
