"""Template tags that put the business page feature on other apps' pages (slice BZ1): the team's links on the dashboard and the page editor, and the directory's link on Perks near me. Each draws nothing while its switch is off."""

from django import template
from django.urls import reverse

from .. import config

register = template.Library()


@register.inclusion_tag("bizpage/_links.html")
def biz_links(org):
    """The team's links for a business: Logo and banner while images are on, Window sticker while the sticker is on, Growth numbers while they are on."""
    links = []
    if org.kind == "business":
        current = config.settings()
        if current.images_enabled:
            links.append((reverse("bizpage:look", args=[org.slug]), "look"))
        if current.sticker_enabled:
            links.append((reverse("bizpage:sticker", args=[org.slug]), "sticker"))
        if current.growth_enabled and org.is_approved:
            links.append((org.get_absolute_url() + "#growth-title", "growth"))
    return {"links": links}


@register.inclusion_tag("bizpage/_directory_link.html")
def biz_directory_link():
    """A link to the directory on Perks near me, while the directory is on."""
    return {"on": config.settings().directory_enabled}
