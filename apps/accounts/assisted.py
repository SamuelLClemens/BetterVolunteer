"""Sign up a volunteer at the nonprofit's own table (P2): the team member reads the consent aloud, types a display name, and the person gets an account with no email and no password, a card and a place on the day."""

from django.db import transaction
from django.utils.translation import gettext as _

from apps.core import paper
from apps.events import services as days
from apps.hours.services import RuleError, may_decide
from apps.levels import services as levels

from .models import AssistedMember, User

CONSENT_VERSION = "2026-11"
DOMAIN = (
    "assisted.bettervolunteer.invalid"  # a reserved name (RFC 2606): no mail can ever leave for it
)
MAX_NAME = 80


def consent_text():
    """The wording the team member reads aloud; its version is stored with the account."""
    return _(
        "Better Volunteer will keep your first name, your hours and your level. "
        "We do not ask for an email address. You may ask this nonprofit to remove your account at any time."
    )


def is_assisted_address(email):
    return email.lower().rstrip(".").endswith(".invalid")


@transaction.atomic
def create(actor, event, name):
    """A new assisted member on `event`, made by `actor` (a Membership of the day's nonprofit)."""
    if not paper.settings().assisted_enabled:
        raise RuleError(_("Signing people up at the table is not open yet."))
    if actor.org_id != event.org_id or not may_decide(actor.role):
        raise RuleError(_("Only owners, admins and coordinators can sign people up at the table."))
    name = " ".join(name.split())[:MAX_NAME]
    if not name:
        raise RuleError(_("Type the volunteer's name."))
    user = User.objects.create_user(f"{_token()}@{DOMAIN}", None, display_name=name)
    AssistedMember.objects.create(
        user=user, org=event.org, created_by=actor.user, consent_version=CONSENT_VERSION
    )
    levels.card_for(user)
    days.join(user, event)
    return user


def _token():
    from secrets import token_hex

    return "m-" + token_hex(8)
