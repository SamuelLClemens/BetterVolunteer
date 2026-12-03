"""A prize draw (BZ9): one pledged prize goes to one member chosen by chance among members who opted in, each with exactly one equal entry. The seed is committed when the draw opens and shown after it; the winner is picked by the published METHOD from the entry list frozen at the close; an unaccepted prize passes to a recorded second draw. Nothing here reads hours, level beyond the pledge's level rule, claims or donations as a weight. The prize becomes a one-unit benefits offer only at acceptance, claimed for the winner in the same step, so it is never on any list."""

import hashlib
import hmac
import secrets
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.benefits import engine, gate
from apps.benefits.models import Offer
from apps.measures import rules
from apps.quests import minors
from apps.rewards.scan import CURRENCY

from . import config
from .draw_models import Draw, DrawEntry, DrawResult

METHOD = "hmac-sha256-v1"
KINDS = ("item", "service", "gift_card")


def _day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def window(pledge, now):
    """(opens_at, closes_at) of a draw pledge: from its first day (or approval) to the end of its last day."""
    opens = max(now, _day_start(pledge.starts_on)) if pledge.starts_on else now
    return opens, _day_start(pledge.ends_on + timedelta(days=1))


def shape(pledge):
    """An unsaved offer with the pledge's rules, read by the gate's level, area and team checks."""
    return Offer(
        business=pledge.organization,
        kind=pledge.kind,
        metro=pledge.metro,
        min_level=pledge.level,
        level_rule="exact" if pledge.audience == "level_exact" else "up",
        currency=CURRENCY.get(pledge.organization.country, ""),
        value_per_unit=Decimal(pledge.face_value_minor or 0) / 100,
    )


def open_for(pledge, now=None):
    """On approval: the pledge's draw, made once with its seed and the seed's commitment. A pledge approved again keeps the draw it has."""
    now = now or timezone.now()
    found = Draw.objects.filter(pledge=pledge).first()
    if found:
        return found
    seed = secrets.token_bytes(32).hex()
    opens, closes = window(pledge, now)
    return Draw.objects.create(
        pledge=pledge, opens_at=opens, closes_at=closes, method=METHOD, seed=seed,
        seed_commit=hashlib.sha256(seed.encode()).hexdigest(),
    )  # fmt: skip


def cancel(pledge):
    """A withdrawn or rejected pledge ends a draw still taking entries; a prize already offered stays offered."""
    Draw.objects.filter(pledge=pledge, state="open").update(state="cancelled")


def entry_refusal(user, draw, now):
    """Why this member may not enter, or "" when they may. Every entry is the same: one per member."""
    pledge = draw.pledge
    offer = shape(pledge)
    cash = pledge.kind == "gift_card"
    if not config.draw_kind_open(pledge.kind):
        return "off"
    if pledge.state != "approved" or pledge.organization.status != "approved":
        return "closed"
    if draw.state != "open" or not draw.opens_at <= now < draw.closes_at:
        return "closed"
    if user.is_staff:
        return "staff"
    st = gate.standing(user, now)
    checks = (
        ("not_active", lambda: not st.active),
        ("under_review", lambda: st.under_review),
        ("minor", lambda: minors.is_minor(user)),
        ("level", lambda: gate.level_fails(st.level, offer)),
        ("area", lambda: not gate.in_area(st, offer)),
        ("own_business", lambda: gate.on_team(user, pledge.organization)),
        ("benefits_safe", lambda: cash and st.safe),
        ("no_tier", lambda: st.monthly_claims < 1),  # below the first fruit nothing is claimed
        ("cash_cap", lambda: cash and not gate.cash_room(gate.Counts(), offer)),
    )
    return next((name for name, failed in checks if failed()), "")


def enter(user, draw, now=None):
    """(True, "") or (False, the reason). Entering twice keeps the one entry."""
    now = now or timezone.now()
    why = entry_refusal(user, draw, now)
    if why:
        return False, why
    DrawEntry.objects.get_or_create(draw=draw, member=user, defaults={"entered_at": now})
    return True, ""


def leave(user, draw, now=None):
    """A member takes their entry back while the draw is open."""
    now = now or timezone.now()
    if draw.state != "open" or now >= draw.closes_at:
        return False
    return DrawEntry.objects.filter(draw=draw, member=user).delete()[0] > 0


def digest(member_ids):
    """SHA-256 of the frozen entry list: member numbers in entry order, comma separated."""
    return hashlib.sha256(",".join(str(pk) for pk in member_ids).encode()).hexdigest()


def pick(seed, draw_pk, round_no, entries_digest, members):
    """The published METHOD: index = HMAC-SHA256(seed, "draw:round:digest") read as a whole number, modulo the members still in the draw (the frozen list minus earlier rounds' members, in entry order)."""
    message = f"{draw_pk}:{round_no}:{entries_digest}".encode()
    mac = hmac.new(bytes.fromhex(seed), message, hashlib.sha256).digest()
    return members[int.from_bytes(mac, "big") % len(members)]


def _offer_round(draw, now):
    """Draw the next round, or mark the draw unclaimed when no rounds or members are left."""
    done = list(draw.results.order_by("round"))
    order = list(draw.entries.order_by("pk").values_list("member_id", flat=True))
    taken = {r.member_id for r in done}
    left = [pk for pk in order if pk not in taken]
    round_no = len(done) + 1
    if not left or round_no > config.settings().draw_rounds:
        draw.state = "unclaimed"
        draw.save(update_fields=["state"])
        return None
    member_id = pick(draw.seed, draw.pk, round_no, draw.entries_digest, left)
    days = timedelta(days=config.settings().draw_accept_days)
    draw.state = "drawn"
    draw.save(update_fields=["state"])
    return DrawResult.objects.create(
        draw=draw, round=round_no, member_id=member_id, offered_at=now, expires_at=now + days
    )


def run(draw, now=None):
    """The draw at the close, once: the entry list is frozen (its count and digest recorded), then round 1 is drawn. Returns the result, or None (not due, already drawn, or nobody entered)."""
    now = now or timezone.now()
    with transaction.atomic():
        draw = Draw.objects.select_for_update().get(pk=draw.pk)
        if draw.state != "open" or now < draw.closes_at:
            return None
        order = list(draw.entries.order_by("pk").values_list("member_id", flat=True))
        draw.drawn_at, draw.entries_count, draw.entries_digest = now, len(order), digest(order)
        draw.save(update_fields=["drawn_at", "entries_count", "entries_digest"])
        return _offer_round(draw, now)


def _pass_on(result, state, now):
    result.state, result.answered_at = state, now
    result.save(update_fields=["state", "answered_at"])
    return _offer_round(result.draw, now)


def _prize(draw, now):
    """The one-unit offer of an accepted prize, made, released and returned for the winner's claim inside the caller's transaction."""
    pledge, limits = draw.pledge, config.settings()
    offer = shape(pledge)
    offer.title, offer.terms, offer.units, offer.stock = pledge.title, pledge.terms, 1, 1
    offer.claim_mode, offer.starts_at, offer.ends_at = "open", now, now + timedelta(days=1)
    offer.use_by = offer.ends_at + timedelta(days=limits.grant_use_by_days)
    offer.per_member_limit, offer.state, offer.decided_at = 1, "approved", now
    offer.created_by, offer.decided_by = pledge.submitted_by, pledge.reviewed_by
    offer.value_per_unit = offer.value_per_unit if pledge.kind == "gift_card" else 0
    offer.save()
    engine.release(offer, now)
    return offer


def respond(user, result, accept, now=None):
    """The member drawn accepts or declines: (True, "") or (False, the reason). Accepting checks the benefit gate in full; a refusal keeps the offer open until it expires, so the member may still fix it."""
    now = now or timezone.now()
    if not config.winners_enabled():
        return False, "off"
    with transaction.atomic():
        draw = Draw.objects.select_for_update().get(pk=result.draw_id)
        result = DrawResult.objects.get(pk=result.pk)
        if result.member_id != user.pk:
            return False, "not_yours"
        if result.state != "offered" or now >= result.expires_at:
            return False, "expired"
        if not accept:
            _pass_on(result, "declined", now)
            return True, ""
        if not config.draw_kind_open(draw.pledge.kind):
            return False, "off"
        hold, why = engine.claim_offer(user, _prize(draw, now), now)
        if hold is None:
            transaction.set_rollback(True)
            return False, why
        result.state, result.answered_at, result.reservation = "accepted", now, hold
        result.save(update_fields=["state", "answered_at", "reservation"])
        draw.state = "awarded"
        draw.save(update_fields=["state"])
        return True, ""


def run_due(now=None):
    """The daily step: draw every closed draw, pass on every offer not answered in time, and delete entry lists past their keeping days. Returns the number of draws and rounds made."""
    now = now or timezone.now()
    if not config.winners_enabled():
        return 0
    made = sum(1 for d in Draw.objects.filter(state="open", closes_at__lte=now) if run(d, now))
    for result in DrawResult.objects.filter(state="offered", expires_at__lte=now):
        with transaction.atomic():
            Draw.objects.select_for_update().get(pk=result.draw_id)
            result = DrawResult.objects.get(pk=result.pk)
            if result.state == "offered":
                made += _pass_on(result, "expired", now) is not None
    purge(now)
    return made


def purge(now=None):
    """Entry lists go draw_keep_days after the close, once no second draw can need them; the count and digest stay."""
    now = now or timezone.now()
    since = now - timedelta(days=config.settings().draw_keep_days)
    due = Draw.objects.filter(closes_at__lte=since, entries_deleted_at__isnull=True).exclude(
        state__in=("open", "drawn")
    )
    gone = 0
    for found in due:
        gone += DrawEntry.objects.filter(draw=found).delete()[0]
        Draw.objects.filter(pk=found.pk).update(entries_deleted_at=now)
    return gone


def entries_shown(draw):
    """The entry count a page may print: nothing under 10 (rules.FLOOR)."""
    n = draw.entries_count if draw.entries_count is not None else draw.entries.count()
    return rules.count(n)


def team_view(pledge):
    """What the business team sees of its draw: the state, the entry count (nothing under 10) and the winner's chosen name, only once the winner has accepted. None without a draw."""
    found = Draw.objects.filter(pledge=pledge).first()
    if found is None:
        return None
    won = found.results.filter(state="accepted").select_related("member").first()
    name = (won.member.display_name if won and won.member else "") if won else None
    return {"draw": found, "count": entries_shown(found), "winner": name}
