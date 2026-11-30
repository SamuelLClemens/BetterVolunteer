"""Roles on an opportunity (OP1): who may add, change and remove them, how a person joins one (at once, by approval, or onto its waiting list), who sees a private site, and copying an opportunity."""

from collections import namedtuple
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Prefetch
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.notify import services as notices
from apps.notify.kinds import ROLE_UPDATE
from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.proposals import rules as proposals
from apps.waivers import rules as waivers

from . import services, skills
from .models import Event, Role, RoleEntry, RoleSkill, SignUp

ROLE_FIELDS = (
    "name",
    "description",
    "spots",
    "min_age",
    "mode",
    "training",
    "screening",
    "physical",
    "accessibility",
    "languages",
    "bring",
    "group_max",
)
MAX_ROLES = 10  # on one opportunity


def with_counts(event, entries=False):
    """The event's roles in order, each with `taken` (confirmed people) and its skills loaded; `entries` also loads who asked or waits (the team's view)."""
    found = event.roles.prefetch_related("skills").annotate(taken=Count("signups"))
    if entries:
        found = found.prefetch_related(
            Prefetch("entries", RoleEntry.objects.select_related("user"))
        )
    return found


JOIN_MESSAGES = {
    "joined": lambda: _("You are signed up. Add the day to your calendar so you do not miss it."),
    "pending": lambda: _("Your request was sent. The team will answer, and you will get a notice."),
    "waiting": lambda: _(
        "This role is full, so you are on its waiting list. You will get a notice if a place opens."
    ),
}
Row = namedtuple(
    "Row", "role state locked"
)  # one role as a visitor sees it; `state` is "", "joined", "pending" or "waiting"


def rows_for(user, event):
    """The roles of a day with what this person has done on each; `locked` when they already hold or asked for one."""
    found = list(with_counts(event))
    state = {}
    if found and user.is_authenticated:
        mine = SignUp.objects.filter(user=user, event=event, role__isnull=False)
        state.update({rid: "joined" for rid in mine.values_list("role_id", flat=True)})
        asked = RoleEntry.objects.filter(user=user, role__event=event)
        state.update(dict(asked.values_list("role_id", "kind")))
    return [Row(role, state.get(role.pk, ""), bool(state)) for role in found]


def site_visible(user, event):
    """The exact address of a private site shows only to the nonprofit's team and to confirmed volunteers; a public site shows to everyone."""
    if not event.private_site:
        return True
    return user.is_authenticated and (
        orgs.role_of(user, event.org) is not None
        or SignUp.objects.filter(user=user, event=event).exists()
    )


def _set_skills(role, required, nice):
    chosen = list(dict.fromkeys([*required, *nice]))
    if len(chosen) > skills.max_per_role():
        raise RuleError(
            _("Choose at most %(count)d skills for one role.") % {"count": skills.max_per_role()}
        )
    if any(not skills.valid(key) for key in chosen):
        raise RuleError(_("Choose skills from the list."))
    role.skills.exclude(skill__in=chosen).delete()
    for key in chosen:
        RoleSkill.objects.update_or_create(
            role=role, skill=key, defaults={"required": key in required}
        )


def _clean(data):
    data = {name: data[name] for name in ROLE_FIELDS if name in data}
    if not skills.checks_enabled():
        data["screening"] = ""  # the requirement is off until legal items 105 and 106 are answered
    return data


@transaction.atomic
def add_role(actor, event, data, required=(), nice=(), alert=True):
    """Add a role to a day that has not ended. A new role that asks for skills tells opted-in members who have one."""
    services._check_runner(actor, event)
    if event.has_ended:
        raise RuleError(_("A volunteer day that has ended cannot be changed."))
    if event.roles.count() >= MAX_ROLES:
        raise RuleError(
            _("One opportunity can have at most %(count)d roles.") % {"count": MAX_ROLES}
        )
    role = Role.objects.create(event=event, position=event.roles.count(), **_clean(data))
    _set_skills(role, required, nice)
    if alert:
        from .skillalerts import notify_role  # imported late: it reads member profiles

        notify_role(role)
    return role


@transaction.atomic
def update_role(actor, role, data, required=(), nice=()):
    """Change a role; spots cannot drop below the people confirmed. More spots open the waiting list."""
    services._check_runner(actor, role.event)
    if role.event.has_ended:
        raise RuleError(_("A volunteer day that has ended cannot be changed."))
    if data.get("spots") is not None and data["spots"] < role.signups.count():
        raise RuleError(_("Spots cannot be fewer than the people already confirmed."))
    for name, value in _clean(data).items():
        setattr(role, name, value)
    role.save()
    _set_skills(role, required, nice)
    promote(role)
    return role


def delete_role(actor, role):
    """Remove a role nobody is confirmed in (people who waited or asked simply lose the request)."""
    services._check_runner(actor, role.event)
    if role.signups.exists():
        raise RuleError(_("People are signed up for this role. Cancel the day or keep the role."))
    role.delete()


# --- Joining ---------------------------------------------------------------------------------------


@transaction.atomic
def join_role(user, event, role):
    """Sign this person up for a role: "joined", "pending" (a team member must approve) or "waiting" (the role is full)."""
    event = Event.objects.select_for_update(of=("self",)).select_related("org").get(pk=event.pk)
    role = event.roles.filter(pk=role.pk).first()
    if role is None:
        raise RuleError(_("Choose one of this day's roles."))
    if not event.org.is_approved or event.is_cancelled or event.has_ended:
        raise RuleError(_("This volunteer day is no longer open."))
    taken = SignUp.objects.filter(user=user, event=event).first()
    if taken is not None:
        if taken.role_id == role.pk:
            return "joined"
        raise RuleError(_("You are already signed up for another role on this day."))
    entry = RoleEntry.objects.filter(user=user, role__event=event).first()
    if entry is not None:
        if entry.role_id == role.pk:
            return entry.kind
        raise RuleError(_("You already asked for another role on this day."))
    if event.capacity is not None and event.is_full:
        raise RuleError(_("This volunteer day is full."))
    waivers.check(user, event)  # C14
    proposals.check_join(user, event)  # EV1
    open_signups = SignUp.objects.filter(user=user, event__ends_at__gt=timezone.now()).count()
    if open_signups >= services.MAX_UPCOMING_SIGNUPS:
        raise RuleError(
            _("You have joined %(count)d upcoming days already. Leave one before joining another.")
            % {"count": services.MAX_UPCOMING_SIGNUPS}
        )
    if role.is_full:
        RoleEntry.objects.create(user=user, role=role, kind="waiting")
        return "waiting"
    if role.mode == "approval":
        RoleEntry.objects.create(user=user, role=role, kind="pending")
        return "pending"
    SignUp.objects.create(user=user, event=event, role=role)
    return "joined"


def _confirm(entry, status="confirmed"):
    role = entry.role
    if status == "confirmed":
        SignUp.objects.get_or_create(user=entry.user, event=role.event, defaults={"role": role})
    notices.send(
        entry.user_id,
        ROLE_UPDATE,
        key=f"role-{role.pk}-{status}",
        event=role.event_id,
        title=role.event.title,
        role=role.name,
        org=role.event.org.name,
        status=status,
    )
    entry.delete()


@transaction.atomic
def decide(actor, entry, approve):
    """A team member confirms or declines a person who asked for an approval role."""
    services._check_runner(actor, entry.role.event)
    if entry.kind != "pending":
        raise RuleError(_("This person is on the waiting list, not waiting for approval."))
    if approve and Role.objects.get(pk=entry.role_id).is_full:
        raise RuleError(_("This role is full. Add a spot first, or decline."))
    from apps.responses import services as responses  # late: N1 listens to this module

    responses.answered(
        entry.user,
        entry.role.event,
        "approved" if approve else "declined",
        by=actor.user,
        kinds=("role_request",),
    )
    _confirm(entry, "confirmed" if approve else "declined")


@transaction.atomic
def promote(role):
    """Move people from the waiting list into free spots, first come first served; each is told once."""
    role = Role.objects.select_related("event__org").get(pk=role.pk)
    if role.event.is_cancelled or role.event.has_ended:
        return 0
    moved = 0
    while not role.is_full:
        entry = role.entries.filter(kind="waiting").select_related("user").first()
        if entry is None:
            break
        _confirm(entry)
        moved += 1
        role = Role.objects.select_related("event__org").get(pk=role.pk)
    return moved


def after_leave(event, user, role_id):
    """A person left a day: drop their requests and offer the freed spot to the waiting list."""
    RoleEntry.objects.filter(user=user, role__event=event).delete()
    if role_id:
        promote(Role(pk=role_id))


# --- Copying ---------------------------------------------------------------------------------------

COPY_FIELDS = (
    "title",
    "description",
    "need",
    "venue_name",
    "address",
    "city",
    "country",
    "latitude",
    "longitude",
    "radius_m",
    "timezone",
    "capacity",
    "ongoing",
    "remote",
    "private_site",
    "schedule",
)


@transaction.atomic
def duplicate(actor, event):
    """A copy of the day, its causes and its roles, a week later (more weeks if it is still in the past)."""
    services._check_runner(actor, event)
    shift = timedelta(weeks=1)
    starts, ends = event.starts_at + shift, event.ends_at + shift
    while ends <= timezone.now():
        starts, ends = starts + shift, ends + shift
    data = {name: getattr(event, name) for name in COPY_FIELDS}
    copy = services.create(actor, {**data, "starts_at": starts, "ends_at": ends}, event.cause_slugs)
    for role in event.roles.prefetch_related("skills"):
        fields = {name: getattr(role, name) for name in ROLE_FIELDS}
        add_role(actor, copy, fields, role.required, role.nice, alert=False)
    return copy
