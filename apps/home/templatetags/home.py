"""Template filters for the member home: the letters inside a round avatar."""

from django import template

register = template.Library()


@register.filter
def initials(name):
    """Up to two capital letters from a name (first letters of its first two words), or "" for no name."""
    return "".join(word[0] for word in str(name or "").split()[:2]).upper()
