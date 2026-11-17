"""One call that gathers what the quests pages and the member home card show (GM1), and the one write quests make: the causes a member follows."""

from dataclasses import dataclass

from django.db import transaction

from apps.accounts import services as accounts
from apps.events import causes as cause_list

from . import days, levelup, minors, passport, rhythm, seasonal, skillquests, steps
from .models import MemberCause


@dataclass(frozen=True)
class Journey:
    """Everything one member sees; the member home card fills only the first three fields."""

    steps: tuple
    rhythm: object  # rhythm.Rhythm
    level_up: object  # levelup.LevelUp or None
    seasonal: tuple = ()
    skills: tuple = ()
    passport: object = None  # passport.Passport
    followed: tuple = ()

    @property
    def steps_done(self):
        return sum(1 for step in self.steps if step.done)

    @property
    def steps_total(self):
        return len(self.steps)

    @property
    def steps_complete(self):
        return self.steps_done == self.steps_total

    @property
    def next_step(self):
        return next((step for step in self.steps if not step.done), None)

    @property
    def celebrating(self):
        """The level-up while it is recent, else None."""
        return self.level_up if self.level_up and self.level_up.recent else None


@accounts.exporter("followed_causes")
def export_followed(user):
    """The causes the member follows, for "Download my data"."""
    return [
        {"cause": row.cause, "since": row.created_at.isoformat()}
        for row in MemberCause.objects.filter(user=user)
    ]


def followed(user):
    """The cause slugs the member follows."""
    return tuple(MemberCause.objects.filter(user=user).values_list("cause", flat=True))


@transaction.atomic
def save_causes(user, slugs):
    """Make these slugs (unknown ones ignored) the causes the member follows."""
    keep = {slug for slug in slugs if cause_list.valid(slug)}
    MemberCause.objects.filter(user=user).exclude(cause__in=keep).delete()
    have = set(MemberCause.objects.filter(user=user).values_list("cause", flat=True))
    MemberCause.objects.bulk_create(
        [MemberCause(user=user, cause=slug) for slug in sorted(keep - have)],
        ignore_conflicts=True,  # a second tap of Save at the same moment adds nothing twice
    )


def build(user, country, today):
    """The whole journey of one member in one country on `today`."""
    entries = days.rows(user)
    verified = days.verified_days(entries, with_causes=True)
    mine = followed(user)
    return Journey(
        steps=steps.first_steps(user),
        rhythm=rhythm.build(verified, today),
        level_up=levelup.current(entries, today),
        seasonal=seasonal.seasonal(verified, country, today),
        skills=skillquests.skill_quests(user),
        passport=passport.build(verified, mine),
        followed=mine,
    )


def passport_of(user):
    """The member's cause passport."""
    verified = days.verified_days(days.rows(user), with_causes=True)
    return passport.build(verified, followed(user))


def home_card(user, today):
    """The slim journey of the member home, from two queries; None while the feature is off for this member."""
    if not minors.may_use(user):
        return None
    entries = days.rows(user)
    return Journey(
        steps=steps.first_steps(user),
        rhythm=rhythm.build(days.verified_days(entries), today),
        level_up=levelup.current(entries, today),
    )
