"""Offer inventory (G4a): a business's owner or admin lists an offer and sends it to staff, and staff approve it before any unit is released; the business may withdraw it. Rules only: the pages and the offers wall wait for slice B7a."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.levels.ladder import all_levels
from apps.orgs import metros
from apps.orgs import services as orgs
from apps.rewards import perkdata
from apps.rewards.scan import CURRENCY

from . import config
from .models import KINDS, LedgerEntry, Offer

MANAGERS = ("owner", "admin")
CENT = Decimal("0.01")


def _largest(model, name):
    """The largest number a DecimalField holds: 10 digits with 2 after the point is 99999999.99."""
    field = model._meta.get_field(name)
    return Decimal(10) ** (field.max_digits - field.decimal_places) - CENT


# What the database holds, so a refusal here is a message and never a failed save (PostgreSQL enforces every one).
TITLE_MAX = Offer._meta.get_field("title").max_length
TERMS_MAX = Offer._meta.get_field("terms").max_length
VALUE_MAX = _largest(Offer, "value_per_unit")
TOTAL_MAX = _largest(LedgerEntry, "value")  # a release writes units times the value of one unit
SMALL_MAX = 32767  # the largest per-member limit the small-integer column holds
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
    if len(offer.title) > TITLE_MAX:
        found["title"] = f"At most {TITLE_MAX} characters."
    if not offer.title.strip() or not offer.terms.strip():
        found["terms"] = "A title and terms are needed: every unit shows them."
    elif len(offer.terms) > TERMS_MAX:
        found["terms"] = f"Terms: at most {TERMS_MAX} characters."
    if not 1 <= offer.units <= limits.max_units:
        found["units"] = f"Between 1 and {limits.max_units} units."
    value = offer.value_per_unit
    if not value.is_finite() or not 0 <= value <= VALUE_MAX or value != value.quantize(CENT):
        found["value_per_unit"] = f"From 0 to {VALUE_MAX:,} with at most two decimals."
    elif value * offer.units > TOTAL_MAX:
        found["value_per_unit"] = f"Units times the value of one cannot pass {TOTAL_MAX:,}."
    if not 1 <= offer.per_member_limit <= min(offer.units, SMALL_MAX):
        found["per_member_limit"] = f"A whole number from 1 to {min(offer.units, SMALL_MAX)}."
    if not 0 <= offer.min_level <= len(all_levels()):
        found["min_level"] = "A level on the ladder."
    if offer.metro and metros.get(offer.metro, offer.business.country) is None:
        found["metro"] = "A metro in the business's own country."
    kinds = offer.categories
    if (
        not isinstance(kinds, list)
        or not all(isinstance(slug, str) and perkdata.valid(slug) for slug in kinds)
        or len(set(kinds)) != len(kinds)
    ):
        found["categories"] = "Only the shop categories, each once."
    if offer.ends_at <= offer.starts_at or offer.use_by < offer.ends_at:
        found["ends_at"] = "It must end after it starts, and be usable at least until it ends."
    elif (offer.ends_at - offer.starts_at).days >= limits.max_days:
        found["ends_at"] = f"An offer runs for less than {limits.max_days} days."
    return found


def _money(value):
    """Money as a Decimal: whole numbers and text are accepted; NaN, infinity and anything else that is not a number is refused."""
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        number = None
    if number is None or not number.is_finite():
        raise ValidationError({"value_per_unit": "A number."})
    return number


def create(user, business, **fields):
    """A new draft offer; its currency follows the business's country and every unit starts in stock."""
    if not may_list(user, business):
        raise PermissionDenied
    unknown = set(fields) - set(FIELDS)
    if unknown:
        raise TypeError(f"unknown offer fields: {sorted(unknown)}")
    offer = Offer(business=business, created_by=user, currency=CURRENCY[business.country])
    for name, value in fields.items():
        setattr(offer, name, _money(value) if name == "value_per_unit" else value)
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
