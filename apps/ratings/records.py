"""Who may read a nonprofit's rating of a volunteer or red flag, and which records still stand (slice RT1). `may_read` is the one rule: every page, list and export asks it, and any later slice (talent search, TL1) must ask it before it shows anything of a record."""

import calendar

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from apps.accounts import services as accounts
from apps.events.models import SignUp
from apps.hours.models import HourEntry
from apps.hours.services import DECIDERS
from apps.orgs.models import Membership
from apps.quests import minors

from . import config
from .models import VolunteerRecord


def add_months(moment, months):
    """`moment` moved by whole months (negative: back); a day the new month lacks becomes that month's last day."""
    year, month0 = divmod(moment.year * 12 + moment.month - 1 + months, 12)
    month = month0 + 1
    return moment.replace(
        year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1])
    )


def cutoff():
    """A red flag posted at or before this moment has ended: it is `flag_months` old (data/ratings.json)."""
    return add_months(timezone.now(), -config.flag_months())


def live():
    """Every record that still stands: all ratings, and each red flag posted after the cutoff."""
    return VolunteerRecord.objects.filter(Q(kind="rating") | Q(created_at__gt=cutoff()))


def ends_on(record):
    """The day a red flag disappears (its day of posting plus the months of data/ratings.json); None for a rating."""
    if not record.is_flag:
        return None
    return add_months(timezone.localtime(record.created_at), config.flag_months()).date()


def is_decider(user, org):
    """True for an owner, admin or coordinator of this approved nonprofit; the team's staff role and everyone else read nothing."""
    if not user.is_authenticated or org.kind != "nonprofit" or not org.is_approved:
        return False
    return Membership.objects.filter(org=org, user=user, role__in=DECIDERS).exists()


def has_hours(org, volunteer):
    """True for a person with verified hours at this nonprofit: the people it may rate."""
    return HourEntry.objects.filter(user=volunteer, org=org, status="verified").exists()


def on_roster(org, volunteer):
    """True for a person on this nonprofit's volunteer list: verified hours here, or a sign-up for one of its days that was not cancelled."""
    if has_hours(org, volunteer):
        return True
    signups = SignUp.objects.filter(user=volunteer, event__org=org)
    return signups.exclude(event__status="cancelled").exists()


def may_read(viewer, record):
    """The one rule. True for the volunteer a record is about and for an owner, admin or coordinator of the nonprofit that wrote it, and for nobody else: not a visitor, another member, another nonprofit, a business or its team, an employer, nor the site's staff (they use the admin, which lists only records a volunteer asked them to review). Always False while the switch is off, once a red flag has ended, after staff removed the record, and for a person under 18."""
    if not config.volunteer_ratings_enabled() or not viewer.is_authenticated:
        return False
    if record.decision == "removed" or minors.is_minor(record.volunteer):
        return False
    if record.is_flag and record.created_at <= cutoff():
        return False
    return viewer.pk == record.volunteer_id or is_decider(viewer, record.org)


def about(user):
    """What nonprofits recorded about this volunteer and they may read, the latest first. Empty while the switch is off."""
    rows = live().filter(volunteer=user).select_related("org", "volunteer")
    return [row for row in rows if may_read(user, row)]


def removed_for(user):
    """Records staff removed after this volunteer's request, for a line of outcome only (who, when, staff's words). Never their content."""
    if not config.volunteer_ratings_enabled() or minors.is_minor(user):
        return []
    return list(
        VolunteerRecord.objects.filter(volunteer=user, decision="removed").select_related("org")
    )


def of_org(org):
    """What this nonprofit's team wrote and still stands, the latest first. Callers check `is_decider` first."""
    rows = live().filter(org=org).select_related("volunteer", "author")
    return [row for row in rows if row.decision != "removed" and not minors.is_minor(row.volunteer)]


def purge():
    """Delete what no longer shows: red flags past their months, and records about anyone now under 18. Returns (flags, minors)."""
    flags, _gone = VolunteerRecord.objects.filter(kind="flag", created_at__lte=cutoff()).delete()
    people = get_user_model().objects.filter(records_about_me__isnull=False).distinct()
    young = [person.pk for person in people if minors.is_minor(person)]
    under_18, _gone = VolunteerRecord.objects.filter(volunteer_id__in=young).delete()
    return flags, under_18


def _entry(record, volunteer=None):
    """One record as plain data; `volunteer` is named only in what a team member wrote."""
    return {
        "nonprofit": record.org.name,
        **({"volunteer": volunteer} if volunteer is not None else {}),
        "kind": record.kind,
        "reason": config.reason_name(record.reason) if record.is_flag else None,
        "categories": {config.category_name(key): mark for key, mark in record.scores.items()},
        "overall": str(record.overall) if record.overall is not None else None,
        "recorded": record.created_at.date().isoformat(),
        "ends": ends_on(record).isoformat() if record.is_flag else None,
        "reply": record.reply,
        "review_asked": record.appealed_at is not None,
        "decision": record.decision,
        "decision_note": record.decision_note,
    }


@accounts.exporter("nonprofit_records")
def export(user):
    """Part of "Download my data": what nonprofits recorded about the person that has not ended (whatever the switch says), and what the person recorded as a team member."""
    about_me = live().filter(volunteer=user).select_related("org")
    written = live().filter(author=user).select_related("org", "volunteer")
    return {
        "about_me": [_entry(row) for row in about_me],
        "written_by_me": [_entry(row, row.volunteer.display_name) for row in written],
    }
