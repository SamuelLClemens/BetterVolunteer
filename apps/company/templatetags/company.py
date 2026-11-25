"""Template tag that puts company volunteering on the dashboards (slice BZ2): a business's link to its Company volunteering page and a nonprofit's link to Team days with the number of requests waiting. Draws nothing while every part is off."""

from django import template
from django.urls import reverse

from .. import config, teamdays

register = template.Library()


@register.inclusion_tag("company/_dash_links.html")
def company_links(org):
    links = []
    current = config.settings()
    if current.any_on and org.is_approved:
        if org.kind == "business":
            links.append((reverse("company:manage", args=[org.slug]), "company", 0))
        elif org.kind == "nonprofit" and current.team_days_enabled:
            links.append(
                (reverse("company:team_days", args=[org.slug]), "days", teamdays.waiting_count(org))
            )
    return {"links": links}
