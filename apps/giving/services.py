"""Rules of a giving pledge (BZ4): an owner or admin of an approved business drafts, changes, sends and withdraws it; staff approve or reject it; every step is a line of the add-only log. A change to a pledge staff already approved sends it back to them. No rule here reads hours or turns them into an amount."""

from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.benefits import config as benefits_config
from apps.levels.ladder import all_levels
from apps.orgs import metros
from apps.orgs import services as orgs
from apps.rewards.scan import CURRENCY

from . import config, grant, screen
from .models import KINDS, GivingPledge, PledgeLine, PledgeOption

MANAGERS = ("owner", "admin")
OPEN = ("draft", "pending", "approved")
AMOUNT_KINDS = ("gift_card", "discount_total", "donation")
FIELDS = (
    "kind", "title", "terms", "face_value_minor", "total_minor", "units", "audience", "level",
    "metro", "starts_on", "ends_on", "extra_percent", "member_limit_minor", "cadence", "show_name",
    "draw",
)  # fmt: skip
BIG = 10**12  # the most a stated amount holds, in cents or agorot


def may_give(user, business):
    """An owner or admin of an approved business in a launch country; nobody else (a draft is seen only by that team and staff)."""
    return (
        business.kind == "business"
        and business.is_approved
        and business.country in CURRENCY
        and orgs.role_of(user, business) in MANAGERS
    )


def log(pledge, kind, actor=None, note=""):
    return PledgeLine.objects.create(pledge=pledge, kind=kind, actor=actor, note=note[:300])


def _amount(value, name, found):
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= BIG:
        found[name] = "A whole amount of 1 or more."


def _discount_terms(pledge, found):
    """BZ7: only a discount total names an extra percent and a limit per member; both are optional and stated, never checked against a member."""
    if pledge.kind != "discount_total":
        if pledge.extra_percent is not None or pledge.member_limit_minor is not None:
            found["extra_percent"] = "Only a discount total states a percent or a limit per member."
        return
    if pledge.extra_percent is not None and not 1 <= pledge.extra_percent <= 100:
        found["extra_percent"] = "A percent from 1 to 100, beyond the base discount."
    limit = pledge.member_limit_minor
    if limit is not None:
        _amount(limit, "member_limit_minor", found)
        if "member_limit_minor" not in found and pledge.total_minor and limit > pledge.total_minor:
            found["member_limit_minor"] = "A limit per member cannot be more than the total."


def _donation_terms(pledge, found):
    """BZ8a: only a donation is once or yearly and may opt in to showing its name; with the switch on, the way it recurs must be said."""
    if pledge.kind != "donation":
        if pledge.cadence or pledge.show_name:
            found["cadence"] = "Only a donation is once or yearly or shows a name."
    elif pledge.cadence not in ("", "once", "yearly"):
        found["cadence"] = "Once or every year."
    elif not pledge.cadence and config.donation_pledges_enabled():
        found["cadence"] = "Say whether it is once or every year."


def problems(pledge):
    """{field: message} for everything the pledge may not state; empty when it may be sent to staff."""
    found, limits = {}, config.settings()
    if pledge.kind not in dict(KINDS):
        return {"kind": "Pick one of the kinds."}
    if not pledge.title.strip() or not pledge.terms.strip():
        found["terms"] = "A title and terms are needed: the page prints them."
    said = screen.refusal(pledge.title, pledge.terms)
    if said:
        found["terms"] = said
    if pledge.kind in ("item", "service"):
        if not pledge.units or not 1 <= pledge.units <= limits.max_units:
            found["units"] = f"Between 1 and {limits.max_units} units."
        if pledge.face_value_minor or pledge.total_minor:
            found["total_minor"] = "A free item or service states no amount."
        if pledge.pk and pledge.units and not found.get("units"):
            shown = sum(pledge.options.values_list("units", flat=True))
            if shown and shown != pledge.units:
                found["units"] = "The sizes must add up to the number of items."
    elif pledge.kind == "gift_card":
        _amount(pledge.face_value_minor, "face_value_minor", found)
        _amount(pledge.total_minor, "total_minor", found)
        if not found and pledge.total_minor < pledge.face_value_minor:
            found["total_minor"] = "The total cannot be less than one card."
        elif not found and pledge.total_minor // pledge.face_value_minor > limits.max_units:
            found["total_minor"] = f"At most {limits.max_units} cards."
    else:
        _amount(pledge.total_minor, "total_minor", found)
        if pledge.face_value_minor or pledge.units:
            found["total_minor"] = "A total only: no card value and no count."
    _discount_terms(pledge, found)
    _donation_terms(pledge, found)
    if pledge.audience not in ("all", "level_up", "level_exact"):
        found["audience"] = "All members, one level, or a level and above."
    elif pledge.audience == "all":
        if pledge.level:
            found["level"] = "A pledge for all members names no level."
    elif not 1 <= pledge.level <= len(all_levels()):
        found["level"] = "A level on the ladder."
    if pledge.metro and metros.get(pledge.metro, pledge.organization.country) is None:
        found["metro"] = "A metro in the business's own country."
    if pledge.starts_on and pledge.ends_on and pledge.ends_on < pledge.starts_on:
        found["ends_on"] = "It cannot end before it starts."
    if pledge.draw:
        _draw_terms(pledge, found)
    return found


def _draw_terms(pledge, found):
    """BZ9: a draw gives exactly one item, service or gift card, has a last day at least draw_min_days after it opens, and only while its switches are on."""
    if not config.draw_kind_open(pledge.kind):
        found["draw"] = "A draw is not open for this kind of pledge."
        return
    one = (
        pledge.total_minor == pledge.face_value_minor
        if pledge.kind == "gift_card"
        else pledge.units == 1
    )
    if not one:
        found["draw"] = "A draw gives exactly one prize: one item, one service or one gift card."
    cap = (
        benefits_config.settings().cash_cap(pledge.currency or "")
        if pledge.kind == "gift_card"
        else None
    )
    if cap is not None and pledge.face_value_minor and Decimal(pledge.face_value_minor) / 100 > cap:
        found["draw"] = "A drawn gift card cannot be more than a member's yearly cap."
    opens = pledge.starts_on or timezone.localdate()
    if not pledge.ends_on or (pledge.ends_on - opens).days + 1 < config.settings().draw_min_days:
        found["ends_on"] = "A draw needs a last day, far enough ahead for members to enter."


def _set_options(pledge, options):
    """Replace the pledge's sizes (a list of (label, units)); only an item or a service has them, and they add up to its units."""
    if not options:
        pledge.options.all().delete()
        return
    labels = [label for label, _units in options]
    if pledge.kind not in ("item", "service") or len(set(labels)) != len(labels):
        raise ValidationError(
            {"options": ["Sizes belong to an item or a service, each named once."]}
        )
    if sum(units for _label, units in options) != pledge.units:
        raise ValidationError({"options": ["The sizes must add up to the number of items."]})
    pledge.options.all().delete()
    PledgeOption.objects.bulk_create(
        PledgeOption(pledge=pledge, label=label, units=units) for label, units in options
    )


def _fill(pledge, fields):
    unknown = set(fields) - set(FIELDS)
    if unknown:
        raise TypeError(f"unknown pledge fields: {sorted(unknown)}")
    for name, value in fields.items():
        setattr(pledge, name, value)
    if pledge.audience == "all":
        pledge.level = 0
    pledge.currency = CURRENCY[pledge.organization.country] if pledge.kind in AMOUNT_KINDS else ""
    if pledge.kind == "gift_card" and pledge.face_value_minor and pledge.total_minor:
        pledge.units = pledge.total_minor // pledge.face_value_minor  # worked out, never typed
    found = problems(pledge)
    if found:
        raise ValidationError(found)


@transaction.atomic
def create(user, business, **fields):
    """A new draft; its country and currency follow the business."""
    if not may_give(user, business):
        raise PermissionDenied
    if business.giving_pledges.filter(state__in=OPEN).count() >= config.settings().max_open_pledges:
        raise ValidationError("This business has as many open pledges as it may keep.")
    options = fields.pop("options", None)
    pledge = GivingPledge(organization=business, country=business.country)
    _fill(pledge, fields)
    pledge.save()
    _set_options(pledge, options)
    log(pledge, "created", user)
    return pledge


@transaction.atomic
def change(user, pledge, **fields):
    """Change a pledge. One staff already approved (or are reading) goes back to waiting: the public text is never what staff did not see."""
    if not may_give(user, pledge.organization):
        raise PermissionDenied
    if pledge.state not in ("draft", "pending", "approved", "rejected"):
        raise ValidationError("This pledge can no longer be changed.")
    was = pledge.state
    options = fields.pop("options", None)
    grant.refuse_rule_change(pledge, fields, options)
    _fill(pledge, fields)
    if options is not None:
        _set_options(pledge, options)
    if was in ("approved", "pending"):
        pledge.state, pledge.reviewed_by, pledge.reviewed_at = "pending", None, None
    pledge.save()
    grant.pause(pledge)  # its offer leaves the wall until staff approve the new words
    log(pledge, "changed", user, "sent back to staff" if was == "approved" else "")
    return pledge


@transaction.atomic
def submit(user, pledge):
    if not may_give(user, pledge.organization):
        raise PermissionDenied
    if pledge.state not in ("draft", "rejected"):
        raise ValidationError("Only a draft can be sent to staff.")
    found = problems(pledge)
    if found:
        raise ValidationError(found)
    pledge.state, pledge.state_note, pledge.submitted_by = "pending", "", user
    pledge.save(update_fields=["state", "state_note", "submitted_by"])
    log(pledge, "submitted", user)
    return pledge


def _decide(staff, pledge, state, note, now):
    if not getattr(staff, "is_staff", False):
        raise PermissionDenied
    if pledge.state != "pending":
        raise ValidationError("Only a pledge waiting for staff can be decided.")
    pledge.state, pledge.state_note = state, note[:300]
    pledge.reviewed_by, pledge.reviewed_at = staff, now or timezone.now()
    pledge.save(update_fields=["state", "state_note", "reviewed_by", "reviewed_at"])
    log(pledge, state, staff, note)
    return pledge


@transaction.atomic
def approve(staff, pledge, now=None):
    """Staff approve a pledge: its words show on the business's page as Stated by the business (while the switch is on)."""
    if not pledge.organization.is_approved:
        raise ValidationError("This pledge's business is not approved.")
    pledge = _decide(staff, pledge, "approved", "", now)
    grant.make_offer(pledge, staff, now)
    return pledge


@transaction.atomic
def reject(staff, pledge, note, now=None):
    if not note.strip():
        raise ValidationError("Say why, so the business can fix it.")
    pledge = _decide(staff, pledge, "rejected", note, now)
    grant.stop(pledge)
    return pledge


@transaction.atomic
def withdraw(user, pledge):
    if not may_give(user, pledge.organization):
        raise PermissionDenied
    if pledge.state in ("withdrawn", "ended"):
        return pledge
    pledge.state = "withdrawn"
    pledge.save(update_fields=["state"])
    grant.stop(pledge)  # unclaimed units go back to the business; claimed vouchers stay good
    log(pledge, "withdrawn", user)
    return pledge


@transaction.atomic
def mark_paid(staff, pledge, note="", now=None):
    """Staff record that the money arrived outside the site (BZ8a): one add-only line per arrival (a yearly pledge gets one each year). The site moves no money and stores no payment detail; the note is for staff and holds no personal data."""
    if not getattr(staff, "is_superuser", False):
        raise PermissionDenied
    if pledge.kind != "donation" or pledge.state != "approved":
        raise ValidationError("Only an approved donation pledge can be marked received.")
    return log(pledge, "paid_outside", staff, note)


def received(pledge):
    """True once staff have marked any money of this pledge received outside the site."""
    return pledge.lines.filter(kind="paid_outside").exists()
