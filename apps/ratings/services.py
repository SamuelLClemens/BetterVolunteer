"""Review and rating rules: who may review a nonprofit and rate its coordinators, what is public, and what each team role may read. Views only ask these functions."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.hours.models import HourEntry
from apps.hours.services import DECIDERS
from apps.orgs.models import Organization
from apps.orgs.services import MANAGERS, RuleError, role_of
from apps.safety import restrictions

from . import config
from .models import ASPECTS, REPORT_REASONS, CoordinatorRating, Review, ReviewReport

MAX_BODY = 1000
MAX_REPLY = 600
MAX_NOTE = 300
SHOWN = 100  # reviews listed on one page


def first_name(user):
    """The name a public review shows: the first word of the display name, never the email."""
    return (user.display_name or "").split(" ")[0] or _("A volunteer")


# --- Who may do what -------------------------------------------------------------------------


def standing_block(user, org):
    """Why this person may not review or rate here, as a sentence for them; None when they may.

    Every review comes from someone who was there: verified hours first. The team of a nonprofit
    never reviews its own nonprofit."""
    if org.kind != "nonprofit" or not org.is_approved:
        return _("Only approved nonprofits can be reviewed.")
    if role_of(user, org) is not None:
        return _(
            "You are on this nonprofit's team, so you cannot review it or rate its coordinators."
        )
    if not HourEntry.objects.filter(user=user, org=org, status="verified").exists():
        return _(
            "Only people with verified hours here can review this nonprofit, so every review comes from someone who was there."
        )
    return None


def may_reply(role):
    return role in MANAGERS


def may_read_ratings(role):
    """Owners and admins read every coordinator's ratings, a coordinator only their own."""
    return role in (*MANAGERS, "coordinator")


# --- Reviews ---------------------------------------------------------------------------------


@transaction.atomic
def save_review(user, org, stars, body="", aspects=None):
    """Write or change the person's one review of this nonprofit. A hidden review stays hidden and a reply stays."""
    block = standing_block(user, org)
    if block:
        raise RuleError(block)
    if restrictions.is_limited(user):
        raise RuleError(restrictions.refusal())
    marks = aspects or {}
    fields = {"stars": stars, "body": body.strip()[:MAX_BODY]}
    fields.update({name: marks.get(name) for name, _label in ASPECTS})
    review, _created = Review.objects.update_or_create(org=org, user=user, defaults=fields)
    return review


def own_review(user, org):
    return Review.objects.filter(org=org, user=user).first()


def delete_review(user, org):
    """Withdraw the person's review; its reports go with it. True when there was one."""
    deleted, _rows = Review.objects.filter(org=org, user=user).delete()
    return bool(deleted)


def report(user, review, reason, note=""):
    """Report a review for staff to read. Reporting twice changes nothing; a report never hides a review."""
    if review.user_id == user.pk:
        raise RuleError(_("You cannot report your own review."))
    if not review.is_published or not review.org.is_approved:
        raise RuleError(_("This review is not shown."))
    if reason not in dict(REPORT_REASONS):
        raise RuleError(_("Choose a reason."))
    _row, created = ReviewReport.objects.get_or_create(
        review=review, reporter=user, defaults={"reason": reason, "note": note.strip()[:200]}
    )
    return created


@transaction.atomic
def reply(mine, review, text):
    """The nonprofit's one public reply. `mine` is the person's membership; a reply cannot be edited or removed by the team."""
    review = Review.objects.select_for_update(of=("self",)).get(pk=review.pk)
    if review.org_id != mine.org_id:
        raise RuleError(_("This review belongs to another organization."))
    if not may_reply(mine.role):
        raise RuleError(_("Only owners and admins can reply in public."))
    if not review.is_published:
        raise RuleError(_("This review is hidden."))
    if review.reply:
        raise RuleError(_("You already replied to this review. A reply cannot be changed."))
    text = text.strip()[:MAX_REPLY]
    if not text:
        raise RuleError(_("Write your reply first."))
    review.reply, review.replied_at, review.replied_by = text, timezone.now(), mine.user
    review.save(update_fields=["reply", "replied_at", "replied_by"])
    return review


def public_reviews(org):
    """The reviews anyone may read: published ones of an approved nonprofit, newest first."""
    if not org.is_approved or org.kind != "nonprofit":
        return Review.objects.none()
    return org.reviews.filter(status="published").select_related("user")[:SHOWN]


def summary(org):
    """Count, average stars and the average of each aspect people answered; None until there is a review."""
    figures = org.reviews.filter(status="published").aggregate(
        count=Count("id"),
        average=Avg("stars"),
        **{f"avg_{name}": Avg(name) for name, _label in ASPECTS},
    )
    if not figures["count"] or not org.is_approved:
        return None
    aspects = [
        (label, round(figures[f"avg_{name}"], 1))
        for name, label in ASPECTS
        if figures[f"avg_{name}"] is not None
    ]
    return {"count": figures["count"], "average": round(figures["average"], 1), "aspects": aspects}


def reviewable(user):
    """(nonprofit, the person's review or None) for every approved nonprofit where they have verified hours and are not on the team."""
    orgs = (
        Organization.objects.filter(
            kind="nonprofit",
            status="approved",
            hour_entries__user=user,
            hour_entries__status="verified",
        )
        .exclude(memberships__user=user)
        .distinct()
    )
    written = {review.org_id: review for review in Review.objects.filter(user=user)}
    return [(org, written.get(org.pk)) for org in orgs]


# --- Private ratings of coordinators ---------------------------------------------------------


def coordinators_of(user, org):
    """The people who verified this volunteer's hours here and still hold a deciding role: the only ones they may rate."""
    decided = HourEntry.objects.filter(
        user=user, org=org, status="verified", decided_by__isnull=False
    ).values("decided_by")
    return (
        get_user_model()
        .objects.filter(pk__in=decided, memberships__org=org, memberships__role__in=DECIDERS)
        .distinct()
        .order_by("display_name", "id")
    )


def rate_coordinator(user, org, coordinator_id, approve, note=""):
    """Approve or not approve one coordinator, with a private note; rating again changes the earlier rating."""
    block = standing_block(user, org)
    if block:
        raise RuleError(block)
    coordinator = coordinators_of(user, org).filter(pk=coordinator_id).first()
    if coordinator is None:
        raise RuleError(_("You can rate only people who verified your hours here."))
    rating, _created = CoordinatorRating.objects.update_or_create(
        org=org,
        coordinator=coordinator,
        volunteer=user,
        defaults={"approve": approve, "note": note.strip()[:MAX_NOTE]},
    )
    return rating


def my_ratings(user, org):
    """The person's ratings here, by coordinator id."""
    return {r.coordinator_id: r for r in CoordinatorRating.objects.filter(org=org, volunteer=user)}


def approval(org):
    """The one public figure: the share of ratings that approve of the nonprofit's coordinators, once enough exist (founder: 5). Otherwise None."""
    if not org.is_approved or org.kind != "nonprofit":
        return None
    totals = org.coord_ratings.aggregate(total=Count("id"), yes=Count("id", filter=Q(approve=True)))
    if totals["total"] < config.min_public_ratings():
        return None
    return {"percent": round(100 * totals["yes"] / totals["total"]), "count": totals["total"]}


def team_ratings(mine):
    """What a team member may read of the private ratings, one row per coordinator, with notes but never a volunteer's name.

    Owners and admins read every coordinator's, a coordinator only their own, staff none."""
    if not may_read_ratings(mine.role):
        return []
    ratings = CoordinatorRating.objects.filter(org=mine.org).select_related("coordinator")
    if mine.role not in MANAGERS:
        ratings = ratings.filter(coordinator=mine.user)
    rows = {}
    for rating in ratings:
        row = rows.setdefault(
            rating.coordinator_id,
            {"coordinator": rating.coordinator, "yes": 0, "total": 0, "notes": []},
        )
        row["total"] += 1
        row["yes"] += rating.approve
        if rating.note:
            row["notes"].append({"note": rating.note, "at": rating.updated_at})  # no volunteer
    for row in rows.values():
        row["percent"] = round(100 * row["yes"] / row["total"])
    return sorted(rows.values(), key=lambda row: (-row["total"], row["coordinator"].pk))


# --- Accounts --------------------------------------------------------------------------------


@accounts.exporter("reviews")
def export(user):
    """Part of "Download my data": reviews written, ratings given and the ratings a coordinator received (no names)."""
    return {
        "reviews": [
            {
                "organization": review.org.name,
                "stars": review.stars,
                "aspects": {name: getattr(review, name) for name, _label in ASPECTS},
                "text": review.body,
                "status": review.status,
                "written": review.created_at.isoformat(),
                "reply": review.reply,
            }
            for review in Review.objects.filter(user=user).select_related("org")
        ],
        "coordinator_ratings_given": [
            {
                "organization": rating.org.name,
                "coordinator": rating.coordinator.display_name,
                "approve": rating.approve,
                "note": rating.note,
            }
            for rating in CoordinatorRating.objects.filter(volunteer=user).select_related(
                "org", "coordinator"
            )
        ],
        "coordinator_ratings_received": [
            {"organization": rating.org.name, "approve": rating.approve, "note": rating.note}
            for rating in CoordinatorRating.objects.filter(coordinator=user).select_related("org")
        ],
    }
