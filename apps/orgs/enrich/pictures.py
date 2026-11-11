"""Who may fetch a nonprofit's logo or cover (R3): anyone, while an `Enrichment` row that is not hidden uses that exact image and the display switch is on. The owner of an image always may (the media rules)."""

from django.db.models import Q

from ..models import Enrichment
from .config import settings

KINDS = ("org_logo", "org_cover")


def can_fetch(image, viewer):
    if not settings().show:
        return False
    return Enrichment.objects.filter(Q(logo=image) | Q(cover=image), hidden=False).exists()
