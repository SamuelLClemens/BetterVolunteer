"""Template tags for the thermometer, so any page with a member's standing can draw it: the compact bar (home, the share card) and the wide bar with its caption (the profile)."""

from django import template

from apps.profiles import thermometer

register = template.Library()


@register.inclusion_tag("profiles/_thermo_bar.html")
def thermo_bar(standing):
    """The compact bar with "N h to <next fruit>". The page loads levels/levels.css and profiles/thermo.css."""
    return {"t": thermometer.build(standing)}


@register.inclusion_tag("profiles/_thermo_wide.html")
def thermo_wide(standing):
    """The full-width bar with its caption above it. The page loads levels/levels.css and profiles/thermo.css."""
    return {"t": thermometer.build(standing)}
