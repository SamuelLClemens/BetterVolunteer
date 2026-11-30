"""Template tags that put after-good socials on other apps' pages (slice SO3): the part of a volunteer day's page and of the recap, and the team's link on the organization page. Each draws nothing while its switch is off, and costs no query then."""

from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

from .. import access, config, hosting, invites, member, replies

register = template.Library()


@register.simple_tag
def socials_styles():
    """The stylesheet of this slice's part of a page, for the page's head: nothing while it is off."""
    if not config.socials_enabled():
        return ""
    return format_html('<link rel="stylesheet" href="{}">', static("socials/socials.css"))


def _panel(context, event, recap):
    if not config.socials_enabled():
        return {"socials": []}
    user = context["request"].user
    rows = member.for_event(user, event)
    if not rows:
        return {"socials": []}
    for social in rows:
        social.full = replies.is_full(social) and social.mine != "going"
    return {
        "socials": rows,
        "event": event,
        "perk_on": access.may_see_perk(user),
        "crews": invites.crews_for(user, event) if recap else [],
        "recap": recap,
        "csrf_token": context.get("csrf_token"),
        "next": context["request"].get_full_path(),
    }


@register.inclusion_tag("socials/_member.html", takes_context=True)
def social_panel(context, event):
    """The socials of a day on the day's page: only for a signed-in adult who is signed up for the day or checked in to it."""
    return _panel(context, event, False)


@register.inclusion_tag("socials/_member.html", takes_context=True)
def social_recap(context, event):
    """The same on the recap, where a member of a crew that signed up for the day can also ask the crew."""
    return _panel(context, event, True)


@register.simple_tag
def socials_link(org):
    """The team's link to the socials page: a partner business, or a nonprofit that runs days."""
    if not config.socials_enabled() or not org.is_approved:
        return ""
    if org.kind == "business" and not hosting.partner(org):
        return ""
    if org.kind not in ("business", "nonprofit"):
        return ""
    from django.utils.translation import gettext

    name = (
        gettext("After-good socials")
        if org.kind == "business"
        else gettext("Socials hosted after your days")
    )
    return format_html(
        '<p class="aside"><a href="{}">{}</a></p>', reverse("socials:manage", args=[org.slug]), name
    )
