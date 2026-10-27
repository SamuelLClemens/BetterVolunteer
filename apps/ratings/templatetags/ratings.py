"""Template parts for ratings: star glyphs, an endorsement's skill names and version, and the two sections other pages include (a nonprofit's reviews, a profile's endorsements)."""

from django import template

from apps.ratings import endorse, services

register = template.Library()
LATEST = 3  # reviews the nonprofit's own page shows before "All reviews"


@register.filter
def star_glyphs(value):
    """Filled and empty stars for a mark from 1 to 5 (an average rounds to the nearest star); read aloud by the label beside them."""
    filled = max(0, min(5, round(value or 0)))
    return "★" * filled + "☆" * (5 - filled)


@register.filter
def first_name(user):
    return services.first_name(user)


@register.filter
def skills(endorsement):
    return endorse.labels(endorsement)


@register.filter
def version(endorsement):
    return endorse.version_of(endorsement)


@register.inclusion_tag("ratings/_org_section.html", takes_context=True)
def org_reviews(context, org):
    """The reviews block on a nonprofit's public page: the figures, the latest reviews and how to write one."""
    if org.kind != "nonprofit" or not org.is_approved:
        return {"show": False}
    user = context["request"].user
    return {
        "show": True,
        "org": org,
        "summary": services.summary(org),
        "approval": services.approval(org),
        "latest": list(services.public_reviews(org))[:LATEST],
        "can_write": user.is_authenticated and services.standing_block(user, org) is None,
    }


@register.inclusion_tag("ratings/_profile_endorsements.html")
def profile_endorsements(user, owner_view=False):
    """What others may read of the accepted endorsements, and for the owner how many still wait for an answer."""
    waiting = len(endorse.of_volunteer(user)["waiting"]) if owner_view else 0
    return {"view": endorse.public_view(user), "waiting": waiting, "owner_view": owner_view}
