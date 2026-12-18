"""The skill picker of the role form (OP1): eight groups, each a closed list of tick boxes that opens when it holds a chosen skill; it works without JavaScript."""

from django import template

from apps.events import skills

register = template.Library()


@register.inclusion_tag("events/_skillpicker.html")
def skill_picker(field):
    chosen = set(field.value() or [])
    return {
        "field": field,
        "count": len(chosen),
        "groups": [
            (name, [(key, label, key in chosen) for key, label in items])
            for _key, name, items in skills.groups()
        ],
    }


@register.filter
def skill_label(key):
    return skills.label(key)
