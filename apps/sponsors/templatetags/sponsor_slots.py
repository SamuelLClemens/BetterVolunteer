"""The sponsor_slot tag: one labelled Sponsored placement on a page, drawn by apps/sponsors/ads.py; it renders nothing while ads are OFF or the member is ad-free."""

from django import template

from apps.sponsors import ads, config

register = template.Library()


@register.inclusion_tag("sponsors/_slot.html", takes_context=True)
def sponsor_slot(context, placement, org=None):
    request = context["request"]
    causes = tuple(org.causes.values_list("cause", flat=True)) if org is not None else ()
    sponsor = ads.visible(request, placement, causes)
    if sponsor is not None:
        ads.count(sponsor, placement)
    return {
        "sponsor": sponsor,
        "adfree_offer": config.switches().adfree_enabled,
    }
