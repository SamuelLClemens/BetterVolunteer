"""Level rules: the level and progress come from verified hours (read only), the card gets a random number, and a short-lived signed token lets a business check it."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.core import signing
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts import services as accounts
from apps.hours import services as hours

from .ladder import Level, all_levels, get, level_for
from .models import Card

CARD_TOKEN_MINUTES = (
    10  # how long a business may rely on a shown card; reopening the card issues a new one
)
CARD_TOKEN_SKEW_SECONDS = 60  # a token issued this far ahead of the server clock is still accepted
CARD_ALPHABET = (
    "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # no I, L, O or U, so a number is easy to read out
)
CARD_LENGTH = 12
SIGNING_PURPOSE = "levels.card.v1"
MAX_TOKEN_LENGTH = 200
NAME_LENGTH = 40


# --- Level and progress ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Standing:
    """Where a person is on the ladder, worked out from their verified minutes each time. Level 0 (START) is a Better Volunteer with no fruit yet."""

    level: Level
    minutes: int  # verified minutes in all
    next_level: Level | None  # None at the top
    minutes_to_next: int
    percent: int  # of the way from this level to the next


@dataclass(frozen=True)
class Step:
    """One rung of the ladder for one reader."""

    level: Level
    state: str  # "unlocked", "current" or "locked"

    @property
    def locked(self):
        return self.state == "locked"


def standing_for(minutes):
    level = level_for(minutes)
    upcoming = get(level.number + 1)
    if upcoming is None:
        return Standing(level, minutes, None, 0, 100)
    done, span = minutes - level.minutes, upcoming.minutes - level.minutes
    return Standing(level, minutes, upcoming, upcoming.minutes - minutes, 100 * done // span)


def standing(user):
    """The person's level and progress: only verified hours count (`hours.totals_for_user`)."""
    return standing_for(hours.totals_for_user(user)["verified"] or 0)


def steps(current=None):
    """The whole ladder for one reader; a visitor (no standing) has every level locked."""
    ladder = []
    for level in all_levels():
        if current is None or level.number > current.level.number:
            state = "locked"
        else:
            state = "current" if level.number == current.level.number else "unlocked"
        ladder.append(Step(level, state))
    return ladder


# --- The member card -------------------------------------------------------------------------------


def _new_number():
    return "".join(secrets.choice(CARD_ALPHABET) for _ in range(CARD_LENGTH))


def card_for(user):
    """The person's card, issued on first use with a random number (never their database id)."""
    card = Card.objects.filter(user=user).first()
    for _attempt in range(5):
        if card:
            return card
        try:
            with transaction.atomic():
                return Card.objects.create(user=user, number=_new_number())
        except IntegrityError:  # a number clash, or a second request issued the card first
            card = Card.objects.filter(user=user).first()
    raise RuntimeError("Could not issue a card number")


def display_number(card):
    """The number in groups of four, for reading aloud: ABCD-EFGH-JKMN."""
    return "-".join(card.number[i : i + 4] for i in range(0, len(card.number), 4))


def first_name(user):
    """The first word of the display name, or "" when there is none: never the email address."""
    words = (user.display_name or "").split()
    return words[0][:NAME_LENGTH] if words and "@" not in words[0] else ""


# --- The token a business checks -------------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    """What the business verify page may show. Only a valid card carries a name and a level."""

    status: str  # "valid", "expired" or "invalid"
    first_name: str = ""
    level: Level | None = None
    expires_at: datetime | None = None

    @property
    def valid(self):
        return self.status == "valid"


def make_token(card, now=None):
    """A signed, short-lived token for the card: `NUMBER.ISSUED:SIGNATURE`."""
    issued = int((now or timezone.now()).timestamp())
    return signing.Signer(salt=SIGNING_PURPOSE).sign(f"{card.number}.{issued}")


def token_expires_at(token_issued_at):
    return token_issued_at + timedelta(minutes=CARD_TOKEN_MINUTES)


def check(token, now=None):
    """Check a token: a tampered or unknown one is invalid, an old one expired; only a valid one names the person."""
    now = now or timezone.now()
    if not token or len(token) > MAX_TOKEN_LENGTH:
        return Check("invalid")
    try:
        number, _dot, issued = signing.Signer(salt=SIGNING_PURPOSE).unsign(token).partition(".")
        issued_at = datetime.fromtimestamp(int(issued), tz=UTC)
    except (signing.BadSignature, ValueError, OverflowError, OSError):
        return Check("invalid")
    if issued_at - now > timedelta(seconds=CARD_TOKEN_SKEW_SECONDS):
        return Check("invalid")
    expires_at = token_expires_at(issued_at)
    if now >= expires_at:
        return Check("expired")
    card = Card.objects.select_related("user").filter(number=number, user__is_active=True).first()
    if card is None:
        return Check("invalid")
    return Check("valid", first_name(card.user), standing(card.user).level, expires_at)


# --- Accounts ---------------------------------------------------------------------------------------


@accounts.exporter("card")
def export(user):
    """Part of "Download my data": the card number, if a card was ever opened."""
    card = Card.objects.filter(user=user).first()
    return {"number": card.number, "issued": card.created_at.isoformat()} if card else None
