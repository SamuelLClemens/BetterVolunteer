"""Endorsements: a coordinator names skills, and may write a recommendation, for a volunteer with verified hours at their nonprofit. Nothing is public until the volunteer accepts it, and an edit asks again."""

from collections import Counter

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.hours.models import HourEntry
from apps.hours.services import DECIDERS
from apps.notify import services as notices
from apps.notify.kinds import ENDORSEMENT_OFFERED
from apps.orgs.services import RuleError

from . import config
from .models import Endorsement
from .services import first_name

MAX_RECOMMENDATION = 600
SHOWN = 100


def may_endorse(role):
    return role in DECIDERS


def version_of(endorsement):
    """A token for the text the volunteer is looking at: accepting an endorsement that changed since is refused."""
    return str(int(endorsement.updated_at.timestamp() * 1_000_000))


def labels(endorsement):
    return [config.skill_name(key) for key in endorsement.skills]


# --- The team's side -------------------------------------------------------------------------


def volunteers_of(org):
    """People with verified hours at this nonprofit, the latest first, with their verified minutes and last day."""
    return (
        get_user_model()
        .objects.filter(hour_entries__org=org, hour_entries__status="verified")
        .annotate(minutes=Sum("hour_entries__minutes"), last_day=Max("hour_entries__worked_on"))
        .order_by("-last_day", "pk")[:SHOWN]
    )


def given_by(mine):
    """The endorsements this team member wrote at this nonprofit, by volunteer id."""
    return {e.volunteer_id: e for e in Endorsement.objects.filter(org=mine.org, endorser=mine.user)}


@transaction.atomic
def endorse(mine, volunteer, skills, recommendation=""):
    """Write or change an endorsement. `mine` is the person's membership. New or changed words wait for the volunteer again."""
    org = mine.org
    if not may_endorse(mine.role):
        raise RuleError(_("Only owners, admins and coordinators can endorse volunteers."))
    if org.kind != "nonprofit" or not org.is_approved:
        raise RuleError(_("Only approved nonprofits can endorse volunteers."))
    if volunteer.pk == mine.user_id:
        raise RuleError(_("You cannot endorse yourself."))
    if not HourEntry.objects.filter(user=volunteer, org=org, status="verified").exists():
        raise RuleError(_("You can endorse people who have verified hours with your nonprofit."))
    keys = list(dict.fromkeys(skills))
    if set(keys) - set(config.skill_keys()):
        raise RuleError(_("Choose skills from the list."))
    if len(keys) > config.max_skills():
        raise RuleError(_("Choose at most %(count)d skills.") % {"count": config.max_skills()})
    text = recommendation.strip()[:MAX_RECOMMENDATION]
    if not keys and not text:
        raise RuleError(_("Choose at least one skill or write a recommendation."))
    existing = Endorsement.objects.filter(org=org, volunteer=volunteer, endorser=mine.user).first()
    if existing is not None:
        if existing.status == "declined":
            raise RuleError(
                _("This volunteer chose not to show your endorsement. It cannot be sent again.")
            )
        if existing.skills == keys and existing.recommendation == text:
            return existing
    endorsement, _created = Endorsement.objects.update_or_create(
        org=org,
        volunteer=volunteer,
        endorser=mine.user,
        defaults={
            "skills": keys,
            "recommendation": text,
            "endorser_role": mine.role,
            "status": "pending",
            "decided_at": None,
        },
    )
    notices.send(
        volunteer.pk,
        ENDORSEMENT_OFFERED,
        key=f"e{endorsement.pk}-{version_of(endorsement)}",
        org=org.name,
    )
    return endorsement


def withdraw(mine, volunteer):
    """Take back an endorsement the team member wrote, whatever its state. True when there was one."""
    deleted, _rows = Endorsement.objects.filter(
        org=mine.org, volunteer=volunteer, endorser=mine.user
    ).delete()
    return bool(deleted)


# --- The volunteer's side --------------------------------------------------------------------


def of_volunteer(user):
    """Everything written about this person, in three lists: waiting, shown (accepted) and hidden (declined)."""
    rows = list(Endorsement.objects.filter(volunteer=user).select_related("endorser", "org"))
    return {
        "waiting": [e for e in rows if e.status == "pending"],
        "shown": [e for e in rows if e.status == "accepted"],
        "hidden": [e for e in rows if e.status == "declined"],
    }


@transaction.atomic
def answer(endorsement, accept, version=""):
    """The volunteer accepts (it becomes public on their public profile) or hides an endorsement. They may change their mind later.

    Accepting needs the version the volunteer read: words the endorser changed meanwhile are never accepted unseen."""
    endorsement = Endorsement.objects.select_for_update(of=("self",)).get(pk=endorsement.pk)
    if accept and version != version_of(endorsement):
        raise RuleError(_("This endorsement changed while you were reading. Please read it again."))
    endorsement.status = "accepted" if accept else "declined"
    endorsement.decided_at = timezone.now()
    endorsement.save(update_fields=["status", "decided_at", "updated_at"])
    return endorsement


def public_view(user):
    """What a profile may show: each skill with how many endorsed it, and the accepted recommendations (name and role, never the nonprofit). None when nothing is accepted."""
    accepted = list(
        Endorsement.objects.filter(volunteer=user, status="accepted").select_related("endorser")
    )
    if not accepted:
        return None
    counts = Counter(key for e in accepted for key in e.skills)
    order = {key: place for place, key in enumerate(config.skill_keys())}
    skills = sorted(counts, key=lambda key: (-counts[key], order.get(key, 99)))
    return {
        "skills": [(config.skill_name(key), counts[key]) for key in skills],
        "recommendations": [
            {
                "text": e.recommendation,
                "name": first_name(e.endorser),
                "role": e.get_endorser_role_display(),
            }
            for e in accepted
            if e.recommendation
        ],
    }


# --- Accounts --------------------------------------------------------------------------------


@accounts.exporter("endorsements")
def export(user):
    """Part of "Download my data": endorsements written about the person and by them, whatever their state."""

    def entry(e, who):
        return {
            "organization": e.org.name,
            who: e.volunteer.display_name if who == "volunteer" else e.endorser.display_name,
            "skills": labels(e),
            "recommendation": e.recommendation,
            "status": e.status,
        }

    return {
        "about_me": [
            entry(e, "endorser")
            for e in Endorsement.objects.filter(volunteer=user).select_related("org", "endorser")
        ],
        "written_by_me": [
            entry(e, "volunteer")
            for e in Endorsement.objects.filter(endorser=user).select_related("org", "volunteer")
        ],
    }
