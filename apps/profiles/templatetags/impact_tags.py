"""The Impact panel as a part any member page can place (IM1): `{% impact_panel %}` draws it for the signed-in member, or nothing while the panel is off for them."""

from django import template

from apps.core import markets
from apps.profiles import impact, impactconfig
from apps.quests import minors

register = template.Library()


@register.inclusion_tag("profiles/_impact.html", takes_context=True)
def impact_panel(context):
    """The panel for the signed-in member; the page loads levels/levels.css, profiles/thermo.css and profiles/impact.css."""
    request = context["request"]
    user = request.user
    if not (user.is_authenticated and impactconfig.panel_enabled() and not minors.is_minor(user)):
        return {"impact": None}
    return {"impact": impact.build(user, country=markets.of(request))}
