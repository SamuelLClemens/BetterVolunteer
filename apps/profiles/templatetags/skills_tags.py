"""The skills block of the profile page (OP1)."""

from django import template

from apps.profiles import skilllist

register = template.Library()


@register.inclusion_tag("profiles/_skills.html")
def profile_skills(user, owner_view=False):
    return {"view": skilllist.view(user), "owner_view": owner_view}
