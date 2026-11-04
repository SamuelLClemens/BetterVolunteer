"""Who may fetch an image (E1): its owner, and nobody else unless a rule is registered for the image's kind. Default deny; E1b registers the photo of a public profile. An image our team hid (E3a) is the owner's alone, whatever a rule says."""

from apps.safety import hide

_rules = {}


def register(kind, rule):
    """`rule(image, viewer) -> bool` says whether this viewer (possibly anonymous) may fetch an image of this kind. Called once, at start-up, by the feature that shows such images."""
    _rules[kind] = rule


def allowed(image, viewer):
    """True for the owner; otherwise only what the kind's registered rule says, and never for a hidden image (that check comes first, so no rule can override it). Staff are viewers like anyone else here; they see a reported image in the admin."""
    if viewer.is_authenticated and viewer.pk == image.owner_id:
        return True
    if hide.is_hidden(image):
        return False
    rule = _rules.get(image.kind)
    return bool(rule and rule(image, viewer))
