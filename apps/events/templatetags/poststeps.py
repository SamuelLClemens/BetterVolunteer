"""The posting form in steps (BV2-2): which fields sit in which step, and the list of problems shown above the form after a refused post."""

from django import template
from django.utils.translation import gettext_lazy as _

register = template.Library()

STEPS = (
    ("about", _("The day"), ("title", "description", "causes")),
    (
        "when",
        _("When"),
        (
            "kind",
            "starts_at",
            "ends_at",
            "timezone",
            "repeat",
            "repeat_until",
            "open_until",
            "schedule",
        ),
    ),
    (
        "where",
        _("Where"),
        ("remote", "venue_name", "address", "city", "country", "pin", "radius_m", "private_site"),
    ),
    ("people", _("Volunteers"), ("capacity", "need", "good_for", "spoken")),
)
LAST = "people"  # fields no step names land here, so none is ever lost


def _role_used(role_form):
    """True when the first role was filled in: the view ignores an empty role, so its errors are not shown."""
    return (
        hasattr(role_form, "is_bound")  # the edit page has no role form (the template passes "")
        and role_form.is_bound
        and bool((role_form.data.get(role_form.add_prefix("name")) or "").strip())
    )


@register.simple_tag
def post_steps(form, role_form=None):
    """The steps as dicts: key, title, the form's bound fields in this step, and whether one has an error."""
    named = {name for _k, _t, names in STEPS for name in names}
    steps = []
    for key, title, names in STEPS:
        fields = [form[name] for name in names if name in form.fields]
        if key == LAST:
            fields += [form[name] for name in form.fields if name not in named]
        failed = any(field.errors for field in fields)
        steps.append({"key": key, "title": title, "fields": fields, "failed": failed})
    if hasattr(role_form, "is_bound"):  # a posting form has the first role as a step of its own
        failed = _role_used(role_form) and bool(role_form.errors)
        steps.append({"key": "role", "title": _("First role"), "fields": [], "failed": failed})
    return steps


@register.simple_tag
def post_problems(form, role_form=None):
    """(target id, label, first message) for every field with an error, to link from the summary."""
    found = []
    for bound_form in (form, role_form if _role_used(role_form) else None):
        if not hasattr(bound_form, "is_bound") or not bound_form.is_bound:
            continue
        for field in bound_form:
            if field.errors:
                found.append((field.auto_id, field.label, field.errors[0]))
    return found
