"""Seed: verified hours, reviews, ratings, endorsements, the cafe's pledge and a redemption, messages, job openings and reports to moderate."""

from datetime import timedelta

from django.utils import timezone

from apps.hours.models import HourEntry
from apps.jobs.models import JobOpening
from apps.messaging.models import Message, MessageReport
from apps.orgs.models import Organization
from apps.ratings.models import CoordinatorRating, Endorsement, Review, ReviewReport
from apps.rewards.models import Pledge, Redemption
from apps.sandbox import helpers
from apps.sandbox.registry import seed

JOBS = [
    ("Volunteer coordinator", "full_time", False, "Lead our volunteer days and train new coaches."),
    ("Outreach intern", "internship", False, "Spread the word at schools and libraries."),
    ("Grant writer", "contract", True, "Write two grant applications from home."),
]


def hours(volunteer, org, count, minutes, every, start_ago, note, decider):
    """`count` verified entries on distinct days, one every `every` days, newest `start_ago` days back."""
    today = timezone.localdate()
    for i in range(count):
        day = today - timedelta(days=start_ago + i * every)
        HourEntry.objects.get_or_create(
            user=volunteer,
            org=org,
            worked_on=day,
            event=None,
            defaults={
                "minutes": minutes,
                "description": note,
                "status": "verified",
                "decided_by": decider,
                "decided_at": timezone.now(),
            },
        )


@seed("activity: hours, reviews, endorsements, pledge, messages, jobs", order=40)
def activity():
    food = Organization.objects.get(name="Harvest Table Food Bank")
    garden = Organization.objects.get(name="Riverside Garden Collective")
    careers = Organization.objects.get(name="Open Doors Careers")
    cafe = Organization.objects.get(name="Sunrise Cafe")
    il_food = Organization.objects.get(name="בנק המזון תל אביב")
    coord, gus, lead = (helpers.user(k) for k in ("coordinator", "gus", "lead"))
    seasoned, maya, new, dana = (helpers.user(k) for k in ("seasoned", "maya", "new", "dana"))
    cafe_owner, yael = helpers.user("business"), helpers.user("yael")

    # Seasoned: 160 verified days of 8 hours over 320 days is 1280 hours, fruit level 16, and Active.
    hours(seasoned, food, 80, 480, 4, 1, "Sorting and serving", coord)
    hours(seasoned, garden, 80, 480, 4, 3, "Planting and watering", gus)
    hours(maya, food, 3, 480, 9, 6, "Packing boxes", coord)  # three days: 24 hours, level 1
    hours(dana, il_food, 2, 180, 7, 7, "מיון תרומות", yael)
    # Waiting for the coordinator to verify.
    for who, org, ago, note in ((maya, food, 1, "Serving lunch"), (new, garden, 2, "Weeding")):
        HourEntry.objects.get_or_create(
            user=who,
            org=org,
            worked_on=timezone.localdate() - timedelta(days=ago),
            event=None,
            defaults={"minutes": 150, "description": note, "status": "pending"},
        )

    review, _ = Review.objects.get_or_create(
        org=food,
        user=seasoned,
        defaults={"stars": 5, "body": "Well run and welcoming.", "impact": 5},
    )
    review.reply, review.replied_at, review.replied_by = "Thank you, Sam!", timezone.now(), coord
    review.save()
    bad, _ = Review.objects.get_or_create(
        org=garden, user=maya, defaults={"stars": 2, "body": "A made-up rude review to moderate."}
    )
    ReviewReport.objects.get_or_create(
        review=bad, reporter=gus, defaults={"reason": "abusive", "note": "Test report"}
    )
    CoordinatorRating.objects.get_or_create(
        org=food,
        coordinator=coord,
        volunteer=seasoned,
        defaults={"approve": True, "note": "Dependable."},
    )
    Endorsement.objects.get_or_create(
        org=food,
        volunteer=seasoned,
        endorser=coord,
        defaults={
            "endorser_role": "owner",
            "skills": ["reliable", "teamwork"],
            "recommendation": "Always on time and kind to everyone.",
            "status": "accepted",
            "decided_at": timezone.now(),
        },
    )

    pledge, _ = Pledge.objects.get_or_create(
        org=cafe,
        defaults={
            "category": "food",
            "address": "2 Test Street, Austin",
            "latitude": "30.2700",
            "longitude": "-97.7400",
            "discount_percent": 5,
            "accepted_by": cafe_owner,
        },
    )
    Redemption.objects.get_or_create(
        pledge=pledge,
        user=seasoned,
        token_issued=1_700_000_000,
        defaults={
            "purchase_cents": 1850,
            "currency": "USD",
            "discount_percent": 5,
            "recorded_by": cafe_owner,
        },
    )

    for title, kind, remote, summary in JOBS:
        JobOpening.objects.get_or_create(
            org=careers,
            title=title,
            defaults={
                "summary": summary,
                "cause": "education",
                "city": "Austin",
                "country": "US",
                "remote": remote,
                "kind": kind,
                "apply_url": "https://example.com/jobs",
                "expires_on": timezone.localdate() + timedelta(days=45),
                "created_by": lead,
            },
        )

    thread = [
        (coord, seasoned, "Hi Sam, can you lead the Saturday crew?"),
        (seasoned, coord, "Yes, happy to. I will bring two friends."),
        (gus, new, "Welcome, Nora! Come and plant with us."),
    ]
    spam = None
    for sender, recipient, body in thread:
        message, _ = Message.objects.get_or_create(
            sender=sender, recipient=recipient, body=body, defaults={"market": "US"}
        )
        spam = message
    MessageReport.objects.get_or_create(reporter=new, message=spam, defaults={"reason": "other"})
