"""The printed card (P1): a long-lived signed token of the card number and version, who may see the holder's name, and reissue. A printed card never signs anyone in and never shows hours."""

from dataclasses import dataclass

from django.core import signing
from django.db import transaction

from apps.events.models import SignUp
from apps.hours.models import HourEntry
from apps.orgs.models import Membership

from . import services
from .ladder import Level
from .models import Card, CardReissue

SIGNING_PURPOSE = "levels.card.print.v1"  # not the salt of the 10-minute business token
MAX_TOKEN_LENGTH = 100
MAX_SCAN_LENGTH = 300  # a scanned card address: the site's address, a language prefix and the token


@dataclass(frozen=True)
class PrintCheck:
    """What a scan of a printed card may show. Everyone: valid, replaced or invalid, and for a valid card the level. Only a team member of an organisation the holder joined a day with or has hours with: the display name and Active."""

    status: str  # "valid", "replaced" or "invalid"
    level: Level | None = None
    name: str | None = None
    active: bool | None = None
    card_id: int | None = None  # for the team's own pages (kiosk, reissue); never shown

    @property
    def valid(self):
        return self.status == "valid"

    @property
    def team_view(self):
        return self.name is not None


def make_token(card):
    """`NUMBER.VERSION` signed with its own salt; it does not expire, a reissue is what ends it."""
    return signing.Signer(salt=SIGNING_PURPOSE).sign(f"{card.number}.{card.version}")


def team_sees(viewer, holder):
    """A signed-in team member of an approved nonprofit where the holder joined a day or has hours."""
    if not (viewer and viewer.is_authenticated):
        return False
    orgs = Membership.objects.filter(
        user=viewer, org__kind="nonprofit", org__status="approved"
    ).values("org_id")
    return (
        SignUp.objects.filter(user=holder, event__org_id__in=orgs).exists()
        or HourEntry.objects.filter(user=holder, org_id__in=orgs).exists()
    )


def token_in(text):
    """The card token inside what a camera read from the card's QR (the address `.../p/<token>`, with a query or a closing slash) or the bare token; text without `/p/` comes back as it is."""
    text = (text or "").strip()
    if len(text) > MAX_SCAN_LENGTH:
        return ""
    if "/p/" in text:
        text = text.rsplit("/p/", 1)[1].split("?", 1)[0].split("#", 1)[0].rstrip("/")
    return text


def card_of(text):
    """The card a token, a scanned card address or a typed number names, with its status: (card, "valid"|"replaced") or (None, "invalid")."""
    text = token_in(text)
    if not text or len(text) > MAX_TOKEN_LENGTH:
        return None, "invalid"
    try:
        number, _dot, version = signing.Signer(salt=SIGNING_PURPOSE).unsign(text).partition(".")
        version = int(version)
    except (signing.BadSignature, ValueError):
        return None, "invalid"
    card = Card.objects.select_related("user").filter(number=number, user__is_active=True).first()
    if card is None:
        return None, "invalid"
    return card, "valid" if card.version == version else "replaced"


def check(token, viewer=None):
    card, status = card_of(token)
    if card is None:
        return PrintCheck("invalid")
    if status == "replaced":
        return PrintCheck("replaced")
    current, member = services.read(card.user)
    if not team_sees(viewer, card.user):
        return PrintCheck("valid", level=current.level)
    name = card.user.display_name or ""
    return PrintCheck(
        "valid", level=current.level, name=name, active=member.active, card_id=card.pk
    )


def card_by_typed_number(text):
    """A card from the number typed as printed (groups of four, any case); None when there is none."""
    number = "".join(ch for ch in (text or "").upper() if ch.isalnum())
    if len(number) != services.CARD_LENGTH:
        return None
    return Card.objects.select_related("user").filter(number=number, user__is_active=True).first()


@transaction.atomic
def reissue(card, actor):
    """Raise the version: the old printed card reads "replaced" at once. The number stays."""
    card = Card.objects.select_for_update().get(pk=card.pk)
    CardReissue.objects.create(card=card, replaced_version=card.version, by=actor)
    card.version += 1
    card.save(update_fields=["version"])
    return card
