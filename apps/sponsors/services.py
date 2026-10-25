"""Sponsorship rules: the plan a business has, who may choose one (the owner of a business that is not rejected or closed), choosing and changing it with an audit line, and what a viewer of the plans page sees."""

from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs import services as orgs
from apps.orgs.models import Organization

from . import catalog
from .models import SponsorshipChange, SponsorshipChoice

OPEN_STATUSES = ("pending", "approved")  # a business may pick a plan while it waits for approval


class PlanSummary(dict):
    """What plan_for returns: key, name, colour and stars. A dict whose keys also read as attributes (plan.name), which is how the business dashboard reads it."""

    __slots__ = ()

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


def summary(plan):
    return PlanSummary(key=plan.key, name=plan.name, colour=plan.colour, stars=plan.stars)


def plan_for(org):
    """The business's plan as a small dict (key, name, colour, stars), or None: no choice yet, a key no longer in the file, or no organization. Other apps read it lazily, so keep the name and the signature."""
    if org is None:
        return None
    key = SponsorshipChoice.objects.filter(org=org).values_list("plan", flat=True).first()
    plan = catalog.get(key) if key else None
    return summary(plan) if plan else None


def may_choose(user, org):
    """Only the owner of a business that is still open picks the plan: it speaks for the whole business. Admins and the rest of the team read it."""
    return (
        org.kind == "business"
        and org.status in OPEN_STATUSES
        and orgs.role_of(user, org) == "owner"
    )


@transaction.atomic
def choose(user, org, key):
    """Record the business's plan. Returns True when it changed, False when it is already that plan. Every change keeps an audit line."""
    plan = catalog.get(key)
    if plan is None:
        raise orgs.RuleError(_("That plan does not exist."))
    org = Organization.objects.select_for_update().get(pk=org.pk)  # two owners cannot race
    if not may_choose(user, org):
        raise orgs.RuleError(_("Only the owner of a business can choose its plan."))
    current = SponsorshipChoice.objects.filter(org=org).first()
    if current and current.plan == plan.key:
        return False
    now = timezone.now()
    SponsorshipChange.objects.create(
        org=org,
        from_plan=current.plan if current else "",
        to_plan=plan.key,
        changed_at=now,
        changed_by=user,
    )
    SponsorshipChoice.objects.update_or_create(
        org=org, defaults={"plan": plan.key, "chosen_at": now, "chosen_by": user}
    )
    return True


@dataclass(frozen=True)
class Viewer:
    """Who is looking at the plans page: a visitor, a person with no business, the owner of one (may choose), or a team member of one (reads only)."""

    kind: str  # visitor, no_business, owner or team
    org: Organization | None = None  # the business the page speaks about
    businesses: tuple = ()  # the businesses this owner may choose for, when there are several
    current: catalog.Plan | None = None  # that business's plan today

    @property
    def may_choose(self):
        return self.kind == "owner"


def viewer(user, slug=""):
    """The viewer's kind and business. An owner of several picks one with the business's slug (the first by default)."""
    if not user.is_authenticated:
        return Viewer("visitor")
    mine = [
        m
        for m in orgs.memberships_of(user)
        if m.org.kind == "business" and m.org.status in OPEN_STATUSES
    ]
    owned = tuple(m.org for m in mine if m.role == "owner")
    if owned:
        org, kind = next((o for o in owned if o.slug == slug), owned[0]), "owner"
    elif mine:
        org, kind = mine[0].org, "team"
    else:
        return Viewer("no_business")
    key = SponsorshipChoice.objects.filter(org=org).values_list("plan", flat=True).first()
    return Viewer(kind, org, owned if len(owned) > 1 else (), catalog.get(key) if key else None)
