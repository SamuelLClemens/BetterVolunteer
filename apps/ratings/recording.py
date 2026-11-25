"""A nonprofit's side of RT1: owners, admins and coordinators rate a volunteer or raise a red flag, change it until the volunteer asks staff to review it, and take it back. Every rule is here; the pages only ask. No free text is stored: a rating is marks for categories and a flag is one reason from a fixed list."""

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.hours.services import DECIDERS
from apps.notify import services as notices
from apps.notify.kinds import RECORD_ABOUT_YOU
from apps.orgs.services import MANAGERS, RuleError
from apps.quests import minors

from . import config, records
from .models import VolunteerRecord


def may_record(mine):
    """Owners, admins and coordinators of an approved nonprofit write ratings and red flags; the team's staff role writes and reads nothing."""
    org = mine.org
    return mine.role in DECIDERS and org.kind == "nonprofit" and org.is_approved


def may_change(mine, record):
    """The person who wrote a record, and the owners and admins of its nonprofit, may change or take it back; nobody may do so for a record about themselves."""
    return (
        record.org_id == mine.org_id
        and record.volunteer_id != mine.user_id
        and (record.author_id == mine.user_id or mine.role in MANAGERS)
    )


def change_block(mine, record):
    """Why this team member may not change or take back a record, in words for the person, or None when they may."""
    if record.volunteer_id == mine.user_id:
        return _("You cannot change or take back a record about yourself.")
    if not may_change(mine, record):
        return _(
            "Only the person who wrote this, or an owner or admin, can change or take it back."
        )
    return None


def _check(mine, volunteer):
    if not config.volunteer_ratings_enabled():
        raise RuleError(_("Ratings and red flags are switched off."))
    if not may_record(mine):
        raise RuleError(
            _("Only owners, admins and coordinators of an approved nonprofit can do this.")
        )
    if volunteer.pk == mine.user_id:
        raise RuleError(_("You cannot rate or flag yourself."))
    if not volunteer.is_active or minors.is_minor(volunteer):
        raise RuleError(_("Nothing can be recorded about this person."))


def _guard_change(mine, record):
    block = change_block(mine, record)
    if block:
        raise RuleError(block)
    if record.appealed_at is not None:
        raise RuleError(
            _(
                "The volunteer asked staff to review this, so it can no longer be changed. You can still take it back."
            )
        )


def _tell(record):
    """Tell the volunteer a record was posted or changed. A change makes a new notice; the words name nothing."""
    stamp = int((record.edited_at or record.created_at).timestamp() * 1_000_000)
    notices.send(record.volunteer_id, RECORD_ABOUT_YOU, key=f"r{record.pk}-{stamp}")


def clean_scores(scores):
    """{category key: 1 to 5} in the file's order from a mapping whose blank values mean not applicable. RuleError for an unknown category, a mark outside 1 to 5, or fewer rated than `min_categories`."""
    keys, found = config.category_keys(), {}
    for key, value in scores.items():
        if key not in keys:
            raise RuleError(_("Rate the categories on the list."))
        if value in (None, ""):
            continue
        try:
            mark = int(value)
        except (TypeError, ValueError):
            raise RuleError(_("Choose a mark from 1 to 5.")) from None
        if not 1 <= mark <= 5:
            raise RuleError(_("Choose a mark from 1 to 5."))
        found[key] = mark
    if len(found) < config.min_categories():
        raise RuleError(
            _("Rate at least %(count)d of the %(total)d categories.")
            % {"count": config.min_categories(), "total": len(keys)}
        )
    return {key: found[key] for key in keys if key in found}


@transaction.atomic
def rate(mine, volunteer, scores):
    """Rate a volunteer who has verified hours here, or change this nonprofit's rating of them (one rating for each nonprofit and volunteer). The volunteer is told."""
    _check(mine, volunteer)
    org = mine.org
    if not records.has_hours(org, volunteer):
        raise RuleError(_("You can rate people who have verified hours with your nonprofit."))
    marks = clean_scores(scores)
    record = (
        VolunteerRecord.objects.select_for_update(of=("self",))
        .filter(org=org, volunteer=volunteer, kind="rating")
        .first()
    )
    if record is None:
        try:
            with transaction.atomic():
                record = VolunteerRecord.objects.create(
                    org=org,
                    volunteer=volunteer,
                    author=mine.user,
                    author_role=mine.role,
                    kind="rating",
                    scores=marks,
                )
        except IntegrityError:
            raise RuleError(
                _("This nonprofit already rated this volunteer. Open the rating to change it.")
            ) from None
        _tell(record)
        return record
    _guard_change(mine, record)
    if record.scores != marks:
        record.scores, record.edited_at = marks, timezone.now()
        record.save(update_fields=["scores", "edited_at"])
        _tell(record)
    return record


def _check_reason(reason):
    if reason not in config.reason_keys():
        raise RuleError(_("Choose a reason from the list."))


def _same_reason(org, volunteer, reason, keep=None):
    found = records.live().filter(org=org, volunteer=volunteer, kind="flag", reason=reason)
    return found.exclude(pk=keep).exists() if keep else found.exists()


@transaction.atomic
def flag(mine, volunteer, reason):
    """Raise a red flag, one reason from the fixed list, about a person on this nonprofit's volunteer list. The volunteer is told. A second live flag for the same reason is refused: change the first."""
    _check(mine, volunteer)
    org = mine.org
    if not records.on_roster(org, volunteer):
        raise RuleError(
            _(
                "You can raise a red flag about people on your volunteer list: those who signed up for one of your days or have verified hours with you."
            )
        )
    _check_reason(reason)
    if _same_reason(org, volunteer, reason):
        raise RuleError(
            _(
                "Your nonprofit already has a red flag with this reason for this person. Change that one instead."
            )
        )
    record = VolunteerRecord.objects.create(
        org=org,
        volunteer=volunteer,
        author=mine.user,
        author_role=mine.role,
        kind="flag",
        reason=reason,
    )
    _tell(record)
    return record


@transaction.atomic
def change_flag(mine, record, reason):
    """Change the reason of a red flag until the volunteer asks staff to review it. Its day of posting, and so its end, stay."""
    found = (
        VolunteerRecord.objects.select_for_update(of=("self",))
        .filter(pk=record.pk, kind="flag")
        .first()
    )
    if found is None:
        raise RuleError(_("This record no longer exists."))
    record = found
    _check(mine, record.volunteer)
    _guard_change(mine, record)
    _check_reason(reason)
    if reason == record.reason:
        return record
    if _same_reason(record.org, record.volunteer, reason, keep=record.pk):
        raise RuleError(
            _(
                "Your nonprofit already has a red flag with this reason for this person. Change that one instead."
            )
        )
    record.reason, record.edited_at = reason, timezone.now()
    record.save(update_fields=["reason", "edited_at"])
    _tell(record)
    return record


@transaction.atomic
def withdraw(mine, record):
    """Take a rating or red flag back: the record is deleted, and an open request for a review ends with it. Allowed even after the volunteer asked for a review."""
    if not config.volunteer_ratings_enabled():
        raise RuleError(_("Ratings and red flags are switched off."))
    block = change_block(mine, record)
    if not may_record(mine) or block:
        raise RuleError(
            block or _("Only owners, admins and coordinators of an approved nonprofit can do this.")
        )
    record.delete()
