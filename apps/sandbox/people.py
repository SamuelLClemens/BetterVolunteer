"""The made-up test people of docs/MASTER-PLAN.md 18.2 whose features exist today. Every address is at example.com; nobody is real. A later slice adds a person here (and a seed file that creates them)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Person:
    key: str
    label: str  # the test person's role
    what: str  # what they exercise (shown on the Sign in as page)
    email: str
    name: str
    country: str
    city: str
    language: str = "en"
    staff: bool = False
    start: str = "member"  # the door they joined by


PEOPLE = [
    Person(
        "new",
        "New volunteer",
        "First steps, Find, sign-up, check-in, the first fruit.",
        "new.volunteer@example.com",
        "Nora Newcomer",
        "US",
        "Austin",
    ),
    Person(
        "fresh",
        "Fresh volunteer",
        "Nothing yet: the welcome card, the empty lists and the guide character (TR2).",
        "fresh.volunteer@example.com",
        "Finn Fresh",
        "US",
        "Austin",
    ),
    Person(
        "seasoned",
        "Seasoned volunteer",
        "A high fruit level: perks, endorsements, quests, messages.",
        "seasoned.volunteer@example.com",
        "Sam Seasoned",
        "US",
        "Austin",
    ),
    Person(
        "coordinator",
        "Nonprofit coordinator",
        "Runs a claimed food bank: days, roles, verifying hours, ratings.",
        "coordinator@example.com",
        "Cora Coordinator",
        "US",
        "Austin",
        start="nonprofit",
    ),
    Person(
        "business",
        "Business owner",
        "Runs a pledged cafe: the pledge, Perks, Scan, the report.",
        "cafe.owner@example.com",
        "Bea Brewer",
        "US",
        "Austin",
        start="business",
    ),
    Person(
        "lead",
        "Company lead",
        "Runs a nonprofit employer with job openings.",
        "company.lead@example.com",
        "Leo Lead",
        "US",
        "Austin",
        start="nonprofit",
    ),
    Person(
        "dana",
        "Israeli volunteer",
        "Hebrew pages, and the offers wall of the Israeli site.",
        "dana.cohen@example.com",
        "דנה כהן",
        "IL",
        "Tel Aviv",
        language="he",
    ),
    Person(
        "staff",
        "Staff moderator",
        "Reports and hiding, claims review, the measures page.",
        "staff.moderator@example.com",
        "Sol Moderator",
        "US",
        "Austin",
        staff=True,
    ),
]

# Supporting cast (also made up): volunteers and owners who fill the world around the six.
EXTRAS = [
    Person("maya", "Volunteer", "", "maya.park@example.com", "Maya Park", "US", "Austin"),
    Person(
        "rita",
        "Shop owner",
        "",
        "rita.retail@example.com",
        "Rita Retail",
        "US",
        "Austin",
        start="business",
    ),
    Person(
        "gus",
        "Garden owner",
        "",
        "gus.gardener@example.com",
        "Gus Gardener",
        "US",
        "Austin",
        start="nonprofit",
    ),
    Person(
        "yael",
        "Israeli nonprofit owner",
        "",
        "yael.levi@example.com",
        "יעל לוי",
        "IL",
        "Tel Aviv",
        language="he",
        start="nonprofit",
    ),
    Person(
        "noam",
        "Israeli nonprofit owner",
        "",
        "noam.bendavid@example.com",
        "Noam Ben-David",
        "IL",
        "Haifa",
        start="nonprofit",
    ),
    Person(
        "aviv",
        "Israeli cafe owner",
        "",
        "aviv.cafe@example.com",
        "אביב שמש",
        "IL",
        "Tel Aviv",
        language="he",
        start="business",
    ),
]

# BZ1: the neighbours who used a business's discount, so the badge tiers have members to count (they never sign in; apps/sandbox/seeds/s66_bizpage.py gives each a use).
NEIGHBOURS = 30
EXTRAS += [
    Person(
        f"neighbour{n:02d}",
        "Neighbour",
        "",
        f"neighbour{n:02d}@example.com",
        f"Neighbour {n:02d}",
        "US",
        "Austin",
    )
    for n in range(1, NEIGHBOURS + 1)
]

BY_KEY = {p.key: p for p in [*PEOPLE, *EXTRAS]}
