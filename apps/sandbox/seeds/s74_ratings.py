"""Seed: ratings of volunteers and red flags (RT1). Harvest Table (Cora's) rated Sam Seasoned and flagged Maya Park for lateness three months ago (Maya answered and asked staff to review it, so Sol has an appeal to hear); it also holds an older flag of Maya's that ended two months ago, which the Clock's purge deletes. Riverside Garden Collective (Gus's) flagged Sam 40 days ago for not following instructions, with no answer yet. Only people who already have verified hours there are used: nobody gets an hour and no offer is touched, so the Clock's results stay as they were."""

from datetime import timedelta

from django.utils import timezone

from apps.orgs.models import Organization
from apps.ratings import records
from apps.ratings.models import VolunteerRecord
from apps.sandbox import helpers
from apps.sandbox.registry import seed

# Nine of the ten categories (Safety awareness did not apply to this role).
SAM_MARKS = {
    "reliability": 5,
    "punctuality": 5,
    "directions": 4,
    "effort": 5,
    "quality": 5,
    "teamwork": 5,
    "respect": 5,
    "communication": 4,
    "initiative": 5,
}
ANSWER = "I was late twice when my bus changed its route. I told the coordinator the second time."
UNANSWERED = {  # a record as it stands before the volunteer does anything with it
    "reply": "",
    "replied_at": None,
    "appealed_at": None,
    "decision": "",
    "decided_at": None,
    "decided_by": None,
    "decision_note": "",
    "edited_at": None,
}


def _put(org, author, volunteer, kind, posted, reason="", scores=None, **more):
    """One record, found by nonprofit, volunteer, kind and reason (so a second run adds nothing), dated `posted`."""
    row, _made = VolunteerRecord.objects.update_or_create(
        org=org,
        volunteer=volunteer,
        kind=kind,
        reason=reason,
        defaults={"author": author, "author_role": "owner", "scores": scores or {}}
        | UNANSWERED
        | more,
    )
    VolunteerRecord.objects.filter(pk=row.pk).update(created_at=posted)
    return row


@seed("Ratings of volunteers and red flags (RT1)", order=74)
def ratings():
    food = Organization.objects.get(name="Harvest Table Food Bank")
    garden = Organization.objects.get(name="Riverside Garden Collective")
    cora, gus = helpers.user("coordinator"), helpers.user("gus")
    sam, maya = helpers.user("seasoned"), helpers.user("maya")
    now = timezone.now()
    _put(food, cora, sam, "rating", now - timedelta(days=20), scores=SAM_MARKS)
    _put(
        food,
        cora,
        maya,
        "flag",
        records.add_months(now, -3),
        reason="lateness",
        reply=ANSWER,
        replied_at=now - timedelta(days=3),
        appealed_at=now - timedelta(days=2),
    )
    _put(food, cora, maya, "flag", records.add_months(now, -26), reason="left_early")
    _put(garden, gus, sam, "flag", now - timedelta(days=40), reason="instructions")
