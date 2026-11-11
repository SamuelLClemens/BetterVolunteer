"""Rules of near-me search: keep a nonprofit's city point current, and let its team choose its causes."""

from django.db import transaction
from django.utils.translation import gettext as _

from apps.events import causes as cause_names
from apps.orgs import services as org_services

from . import places
from .models import OrgCause, OrgPlace

MAX_CAUSES = 5


def sync(org):
    """Make the nonprofit's point match its city and country (a business has none); called whenever an organization is saved."""
    if org.kind != "nonprofit":
        OrgPlace.objects.filter(org=org).delete()
        return
    found = places.locate(org.country, org.city)
    OrgPlace.objects.update_or_create(
        org=org,
        defaults={
            "country": org.country,
            "latitude": found.latitude if found else None,
            "longitude": found.longitude if found else None,
        },
    )


def set_causes(org, role, slugs):
    """Replace the nonprofit's causes. Owners and admins only; at most MAX_CAUSES, each one a known cause."""
    if not org_services.may_edit(role):
        raise org_services.RuleError(_("Only owners and admins can change this."))
    chosen = [s for s in dict.fromkeys(slugs) if cause_names.valid(s)]
    if len(chosen) > MAX_CAUSES:
        raise org_services.RuleError(_("Choose at most %(n)d causes.") % {"n": MAX_CAUSES})
    with transaction.atomic():
        OrgCause.objects.filter(org=org).exclude(cause__in=chosen).delete()
        for slug in chosen:
            OrgCause.objects.get_or_create(org=org, cause=slug)
