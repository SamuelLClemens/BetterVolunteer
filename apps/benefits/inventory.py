"""Offer inventory (G4a): a business's owner or admin lists an offer and sends it to staff, and staff approve it before any unit is released; the business may withdraw it. Rules only: the pages and the offers wall wait for slice B7a."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.levels.ladder import all_levels
from apps.orgs import metros
from apps.orgs import services as orgs
from apps.rewards import perkdata
from apps.rewards.scan import CURRENCY

from . import config
from .models import KINDS, Offer

MANAGERS = ("owner", "admin")
FIELDS = (
    "kind",
    "title",
    "terms",
    "units",
    "value_per_unit",
    "metro",
    "min_level",
    "categories",
    "starts_at",
    "ends_at",
    "use_by",
    "per_member_limit",
)


def may_list(user, business):
    """An owner or admin of an approved business in a launch country lists offers; nobody else."""
    return (
        business.kind == "business"
        and business.is_approved
        and business.country in CURRENCY
        and orgs.role_of(user, business) in MANAGERS
    )


def problems(offer):
    """{field: message} for every number, date, area or category the offer may not have; empty when it may be sent."""
    needed = ("kind", "title", "terms", "units", "value_per_unit", "starts_at", "ends_at", "use_by")
    missing = [name for name in needed if getattr(offer, name) in (None, "")]
    if missing:
        return dict.fromkeys(missing, "Required.")
    found, limits = {}, config.settings()
    if offer.kind not in dict(KINDS):
        found["kind"] = "Pick one of the kinds."
    if not offer.title.strip() or not offer.terms.strip():
        found["terms"] = "A title and terms are needed: every unit shows them."
    if not 1 <= offer.units <= limits.max_units:
        found["units"] = f"Between 1 and {limits.max_units} units."
    if offer.value_per_unit is None or offer.value_per_unit < 0:
        found["value_per_unit"] = "The value of one unit cannot be negative."
    if not 1 <= offer.per_member_limit <= offer.units:
        found["per_member_limit"] = "At least one, and no more than the units."
    if not 0 <= offer.min_level <= len(all_levels()):
        found["min_level"] = "A level on the ladder."
    if offer.metro and metros.get(offer.metro, offer.business.country) is None:
        found["metro"] = "A metro in the business's own country."
    if not isinstance(offer.categories, list) or not all(map(perkdata.valid, offer.categories)):
        found["categories"] = "Only the shop categories."
    if offer.ends_at <= offer.starts_at or offer.use_by < offer.ends_at:
        found["ends_at"] = "It must end after it starts, and be usable at least until it ends."
    elif (offer.ends_at - offer.starts_at).days >= limits.max_days:
        found["ends_at"] = f"An offer runs for less than {limits.max_days} days."
    return found


def create(user, business, **fields):
    """A new draft offer; its currency follows the business's country and every unit starts in stock."""
    if not may_list(user, business):
        raise PermissionDenied
    unknown = set(fields) - set(FIELDS)
    if unknown:
        raise TypeError(f"unknown offer fields: {sorted(unknown)}")
    offer = Offer(business=business, created_by=user, currency=CURRENCY[business.country])
    for name, value in fields.items():
        setattr(offer, name, value)
    if offer.use_by is None:
        offer.use_by = offer.ends_at
    found = problems(offer)
    if found:
        raise ValidationError(found)
    offer.stock = offer.units
    offer.save()
    return offer


def submit(user, offer):
    """Send a draft (or an offer staff did not approve) to staff; from now on its numbers are fixed."""
    if not may_list(user, offer.business):
        raise PermissionDenied
    if offer.state not in ("draft", "rejected"):
        raise ValidationError("Only a draft can be sent to staff.")
    found = problems(offer)
    if found:
        raise ValidationError(found)
    offer.state, offer.state_note = "pending", ""
    offer.save(update_fields=["state", "state_note"])
    return offer


def _decide(staff, offer, state, note, now):
    if not getattr(staff, "is_staff", False):
        raise PermissionDenied
    if offer.state != "pending":
        raise ValidationError("Only an offer waiting for staff can be decided.")
    offer.state, offer.state_note = state, note[:300]
    offer.decided_by, offer.decided_at = staff, now or timezone.now()
    offer.save(update_fields=["state", "state_note", "decided_by", "decided_at"])
    return offer


def approve(staff, offer, now=None):
    """Staff approve an offer: from its start it releases units (while the engine is on). An ended offer or a business that is no longer approved is refused."""
    now = now or timezone.now()
    if offer.ends_at <= now or not offer.business.is_approved:
        raise ValidationError("This offer has ended or its business is not approved.")
    return _decide(staff, offer, "approved", "", now)


def reject(staff, offer, note, now=None):
    """Staff do not approve an offer and say why; the business may fix it and send it again."""
    return _decide(staff, offer, "rejected", note, now)


def withdraw(user, offer):
    """The business takes an offer back: nothing more is released or held, and the next run returns its stock and pool; units already held or claimed stay valid."""
    if orgs.role_of(user, offer.business) not in MANAGERS:
        raise PermissionDenied
    if offer.state == "withdrawn":
        return offer
    offer.state = "withdrawn"
    offer.save(update_fields=["state"])
    return offer
