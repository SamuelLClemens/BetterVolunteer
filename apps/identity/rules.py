"""Who may be checked, how a check starts and ends, and what the rest of the site may ask (slice ID1). Only the outcome is kept; the provider's session is deleted by API right after (legal items 510 to 518)."""

import logging
from datetime import date

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.quests import minors

from . import client, config
from .models import IdentityCheck

logger = logging.getLogger(__name__)
CHECKERS = ("owner", "admin", "coordinator")  # who may record a check made in person


def latest(user, state=None):
    rows = IdentityCheck.objects.filter(user=user)
    return (rows.filter(state=state) if state else rows).first()


def is_verified(user):
    """True once an outcome of "verified" exists; never asks the provider."""
    return IdentityCheck.objects.filter(user=user, state="verified").exists()


def is_over_18(user):
    """True only when a verified outcome says over 18; an unknown age is not over 18."""
    return IdentityCheck.objects.filter(user=user, state="verified", over_18=True).exists()


def needed(user, moment):
    """Whether a moment (docs/PLAN.md, decision 3) now asks this person for a check. False while the provider is off, for a minor and for someone already verified, so with the switch unset nothing new is asked anywhere."""
    if not config.moment_on(moment) or minors.is_minor(user):
        return False
    return not is_verified(user)


def start(user, callback, moment=""):
    """Begin a hosted check and return the address to send the member to."""
    if not config.provider_on():
        raise RuleError(_("Identity checks are not available."))
    if minors.is_minor(user):
        raise RuleError(_("Identity checks are not open to members under 18."))
    if is_verified(user):
        raise RuleError(_("Your identity is already checked."))
    IdentityCheck.objects.filter(user=user, state="pending", method="provider").delete()
    check = IdentityCheck.objects.create(
        user=user, method="provider", provider=config.PROVIDER, moment=moment[:20]
    )
    try:
        session, url = client.create_session(check.pk, callback)
    except client.ProviderError as problem:
        check.delete()
        logger.warning("identity: could not start a session (%s)", problem)
        raise RuleError(_("The check could not be started. Please try again later.")) from problem
    check.reference = session
    check.save(update_fields=["reference"])
    return url


def _adult(born, today):
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return years >= 18


def _birth(payload):
    """The date of birth the provider reports, if any; used to decide over 18 and then dropped."""
    found = (payload.get("decision") or {}).get("id_verifications") or [{}]
    try:
        return date.fromisoformat(str(found[0].get("date_of_birth") or ""))
    except (ValueError, AttributeError, IndexError, TypeError):
        return None


def finish(payload):
    """Apply a verified webhook body. Returns the check changed, or None for a session we do not know, one already finished and a status that is not final. Keeps the outcome only, then deletes the provider's session."""
    status = str(payload.get("status", "")).lower()
    session = payload.get("session_id")
    if status not in ("approved", "declined") or not isinstance(session, str) or not session:
        return None
    today = timezone.now().date()
    with transaction.atomic():
        check = (
            IdentityCheck.objects.select_for_update()
            .filter(reference=session, method="provider", state="pending")
            .first()
        )
        if check is None or str(payload.get("vendor_data", "")) != str(check.pk):
            return None
        born = _birth(payload)
        check.state = "verified" if status == "approved" else "declined"
        check.checked_on = today
        if check.state == "verified":
            check.over_18 = None if born is None else _adult(born, today)
        check.save(update_fields=["state", "checked_on", "over_18"])
    delete_provider_copy(check)
    return check


def delete_provider_copy(check):
    """Delete the provider's session; on failure the row stays marked undeleted and `manage.py delete_provider_sessions` retries."""
    try:
        client.delete_session(check.reference)
    except client.ProviderError as problem:
        logger.warning("identity: provider session %s not deleted (%s)", check.pk, problem)
        return False
    check.provider_deleted_at = timezone.now()
    check.save(update_fields=["provider_deleted_at"])
    return True


def record_in_person(org, checker, person, document_type, verified, over_18):
    """A team member records a check they made with the person in front of them. Nothing is copied: the kind of document, the outcome and the team member's name are kept."""
    if not config.in_person_on():
        raise RuleError(_("Checks in person are not available."))
    if orgs.role_of(checker, org) not in CHECKERS:
        raise RuleError(_("Only owners, admins and coordinators may record a check."))
    if person.pk == checker.pk:
        raise RuleError(_("You cannot record your own check."))
    if document_type not in config.document_types():
        raise RuleError(_("Choose the kind of document you saw."))
    if minors.is_minor(person):
        raise RuleError(_("Identity checks are not open to members under 18."))
    if not person.signups.filter(event__org=org).exists():
        raise RuleError(_("Choose a volunteer who has joined one of your days."))
    return IdentityCheck.objects.create(
        user=person,
        method="in_person",
        state="verified" if verified else "declined",
        over_18=bool(over_18) if verified else None,
        checked_on=timezone.now().date(),
        checked_by=checker,
        org=org,
        document_type=document_type,
    )
