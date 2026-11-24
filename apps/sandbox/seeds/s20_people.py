"""Seed: the six test people and the supporting cast exist, with the days they signed up for and the causes they follow."""

from apps.events.models import Event, Role, SignUp
from apps.quests.models import MemberCause
from apps.sandbox import helpers
from apps.sandbox.people import EXTRAS, PEOPLE
from apps.sandbox.registry import seed

CAUSES = {"seasoned": ["food", "housing", "education"], "maya": ["environment", "children"]}
# person key -> [(day title, role name or "")]
SIGN_UPS = {
    "new": [("Sort and pack donations", "Sorter")],
    "seasoned": [("Plant the spring beds", "Planter"), ("Serve lunch", "Server")],
    "maya": [("Sort and pack donations", "Sorter"), ("Plant the spring beds", "Watering crew")],
    "dana": [("מיון תרומות ואריזת סלים", "ממיין")],
}


@seed("people: the test people and the supporting cast", order=20)
def people():
    for person in [*PEOPLE, *EXTRAS]:
        helpers.user(person.key)
    for key, causes in CAUSES.items():
        for cause in causes:
            MemberCause.objects.get_or_create(user=helpers.user(key), cause=cause)
    for key, days in SIGN_UPS.items():
        member = helpers.user(key)
        for title, role_name in days:
            event = Event.objects.get(title=title)
            role = Role.objects.filter(event=event, name=role_name).first() if role_name else None
            SignUp.objects.get_or_create(event=event, user=member, defaults={"role": role})
