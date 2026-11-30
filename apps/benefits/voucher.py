"""Vouchers (D3): a unit a member claimed is shown as a voucher with a signed code, and a team member of the business records it as used, once, before its use-by time. The code holds only the unit's number and a signature, never a name; the one-time rule is `engine.redeem` (state and ledger, under the offer's lock)."""

from django.core import signing
from django.utils import timezone
from django.utils.translation import gettext as _

from . import engine
from .models import Reservation

SALT = "benefits.voucher"


def make_token(hold):
    return signing.Signer(salt=SALT).sign(str(hold.pk))


def token_in(text):
    """The code from pasted text: the bare code, or the whole link."""
    text = (text or "").strip().split("?")[0].rstrip("/")
    return text.rsplit("/", 1)[-1] if "/redeem/" in text else text


def hold_for(token):
    """The unit a code names, or None for a code that was altered or names nothing."""
    try:
        number = int(signing.Signer(salt=SALT).unsign(token or ""))
    except (signing.BadSignature, ValueError):
        return None
    return Reservation.objects.select_related("offer__business").filter(pk=number).first()


def status(hold, now=None):
    """What a unit is as a voucher: "ready", "used" or "ended" (expired, returned or never claimed)."""
    now = now or timezone.now()
    if hold.state == "redeemed":
        return "used"
    if hold.state == "claimed" and now < hold.offer.use_by:
        return "ready"
    return "ended"


def redeem(user, hold):
    """Record the unit as used: (True, "") or (False, one plain sentence)."""
    done, why = engine.redeem(user, hold)
    return (True, "") if done else (False, refusal(why))


def refusal(why):
    texts = {
        "not_team": _(
            "Only people on the team of the business that gave this voucher can record it."
        ),
        "own": _("You cannot record your own voucher."),
        "redeemed": _("This voucher was already used. Nothing was recorded."),
        "too_late": _("This voucher is past its use-by time. Nothing was recorded."),
    }
    return texts.get(why, _("This voucher is not valid. Nothing was recorded."))
