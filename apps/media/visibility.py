"""Who may fetch an image (E1): its owner, and nobody else unless a rule is registered for the image's kind. Default deny; E1b registers the photo of a public profile."""

_rules = {}


def register(kind, rule):
    """`rule(image, viewer) -> bool` says whether this viewer (possibly anonymous) may fetch an image of this kind. Called once, at start-up, by the feature that shows such images."""
    _rules[kind] = rule


def allowed(image, viewer):
    """True for the owner; otherwise only what the kind's registered rule says. Staff are viewers like anyone else."""
    if viewer.is_authenticated and viewer.pk == image.owner_id:
        return True
    rule = _rules.get(image.kind)
    return bool(rule and rule(image, viewer))
