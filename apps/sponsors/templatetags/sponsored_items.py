"""The tags that draw a sponsor on a volunteer day, a quest or a metro's thermometer (slices BZ3 and GM2): both render `sponsors/_sponsored.html`, which always carries the word Sponsored, and nothing at all while no live sponsor may be shown to this viewer."""

from django import template

from apps.sponsors import sponsored

register = template.Library()


@register.inclusion_tag("sponsors/_sponsored.html", takes_context=True)
def sponsored_day(context, event, css=""):
    """The sponsor line of a volunteer day; `css` adds a class to it."""
    request = context.get("request")
    item = sponsored.for_day(request, event.pk) if request is not None else None
    return {"item": item, "css": css}


@register.inclusion_tag("sponsors/_sponsored.html", takes_context=True)
def sponsored_quest(context, key, css=""):
    """The sponsor line of a quest, by its id in data/quests.json."""
    request = context.get("request")
    item = sponsored.for_quest(request, key) if request is not None else None
    return {"item": item, "css": css}


@register.inclusion_tag("sponsors/_sponsored.html", takes_context=True)
def sponsored_goal(context, metro_id, css=""):
    """The sponsor line of a metro's monthly thermometer, by the metro's id in data/metros.json."""
    request = context.get("request")
    item = sponsored.for_goal(request, metro_id) if request is not None else None
    return {"item": item, "css": css}
