"""What a nonprofit's team may see and keep about its volunteers (NP2): the list, the tags and the private note. Only the nonprofit's own team reads any of it; the person, a visitor and another organisation never do (the pages reach it through `orgs.access.manage`)."""

import re
from collections import Counter
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.utils.translation import gettext as _

from apps.events.services import RUNNERS
from apps.orgs.services import RuleError

from . import config
from .models import VolunteerNote
from .stats import Counts


@dataclass
class Person:
    user: object
    counts: Counts
    tags: list
    share: int | None  # percent of past days they came to, None while there are too few days
    note: str = ""
    skills: list = field(default_factory=list)  # labels, filled in for the people on the page


def may_write(role):
    """Owners, admins and coordinators change tags and notes and download the list; the rest of the team reads."""
    return role in RUNNERS


def split_tags(text):
    return [tag for tag in text.split(",") if tag]


def clean_tags(raw):
    """Up to `tags_max` short tags from comma-separated words: trimmed, lower case, no repeats, long ones cut."""
    limit, found = config.settings(), []
    for part in re.sub(r"[\x00-\x1f\x7f]", ",", raw).split(","):
        tag = re.sub(r"\s+", " ", part).strip().lower()[: limit.tag_length].strip()
        if tag and tag not in found:
            found.append(tag)
    return found[: limit.tags_max]


def _order(person):
    counts = person.counts
    if (
        counts.upcoming and counts.next_at
    ):  # whoever comes next, soonest first, then the rest by last visit
        return (0, counts.next_at.timestamp(), person.user.pk)
    return (1, -(counts.last_at.timestamp() if counts.last_at else 0), person.user.pk)


def everyone(org, found, who="", tag="", query=""):
    """The nonprofit's volunteers as `Person` rows. `who`: "upcoming" (a day still to come) or "missed" (a past day they did not come to); `tag` is one whole tag; `query` is part of a name."""
    users = get_user_model().objects.filter(pk__in=found.people, is_active=True)
    noted = {row.user_id: row for row in VolunteerNote.objects.filter(org=org)}
    limit, rows = config.settings(), []
    for user in users.only("id", "display_name"):
        counts, row = found.people[user.pk], noted.get(user.pk)
        tags = split_tags(row.tags) if row else []
        if (who == "upcoming" and not counts.upcoming) or (who == "missed" and not counts.missed):
            continue
        if (tag and tag not in tags) or (
            query and query.casefold() not in user.display_name.casefold()
        ):
            continue
        note = row.note if row and limit.notes_enabled else ""
        rows.append(Person(user, counts, tags, counts.share(limit.reliability_min_days), note))
    return sorted(rows, key=_order)


def tag_counts(org, found):
    """{tag: people} across this nonprofit's volunteers, the most used first."""
    tally = Counter()
    for row in VolunteerNote.objects.filter(org=org, user_id__in=found.people).exclude(tags=""):
        tally.update(split_tags(row.tags))
    return dict(tally.most_common())


def save(mine, user, found, tags, note=None):
    """Keep this person's tags (and the note, while notes are on) for the actor's nonprofit. `note` None leaves the note as it was."""
    if not may_write(mine.role):
        raise RuleError(_("Only owners, admins and coordinators can change tags and notes."))
    if mine.org.kind != "nonprofit" or user.pk not in found.people:
        raise RuleError(_("This person has not signed up for your days."))
    row = VolunteerNote.objects.filter(org=mine.org, user=user).first() or VolunteerNote(
        org=mine.org, user=user
    )
    kept = clean_tags(tags)
    row.tags = f",{','.join(kept)}," if kept else ""
    if note is not None and config.settings().notes_enabled:
        row.note = note.strip()
    row.updated_by = mine.user
    if row.tags or row.note:
        row.save()
    elif row.pk:
        row.delete()
    return row
