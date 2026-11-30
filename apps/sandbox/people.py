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
        "gus",
        "Garden owner",
        "Runs Riverside Garden Collective: answers team day requests, reads company volunteer grants on the hours report.",
        "gus.gardener@example.com",
        "Gus Gardener",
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
        "Dana Cohen (her name is in Hebrew letters): Hebrew pages, and the offers wall of the Israeli site.",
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
    Person(
        "cleo",
        "Crew volunteer",
        "Crews and bring a buddy: a place held by her crew, a waiting list, the share links.",
        "crew.volunteer@example.com",
        "Cleo Crew",
        "US",
        "Brooklyn",
    ),
    Person(
        "remy",
        "Volunteer after a day",
        "Recaps, kudos, day chat, following and the calm list: a recap with people met, a chat that is open and one that is read only.",
        "remy.recap@example.com",
        "Remy Recap",
        "US",
        "Austin",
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

# BZ2: the colleagues on Sunrise Cafe's volunteering team (they never sign in; apps/sandbox/seeds/s70_company.py joins them and gives them hours).
COLLEAGUES = 14
EXTRAS += [
    Person(
        f"colleague{n:02d}",
        "Colleague",
        "",
        f"colleague{n:02d}@example.com",
        f"Colleague {n:02d}",
        "US",
        "Austin",
    )
    for n in range(1, COLLEAGUES + 1)
]

# NP3: the owner of Brooklyn Neighbors Pantry, a made-up nonprofit in a listed launch metro (the other American ones are in Austin, which is in none), so the Get help search has an area to show (apps/sandbox/seeds/s72_gethelp.py). Rosa never signs in.
EXTRAS += [
    Person(
        "rosa",
        "Pantry owner",
        "",
        "rosa.pantry@example.com",
        "Rosa Pantry",
        "US",
        "Brooklyn",
        start="nonprofit",
    )
]

# SO1: Cleo's crew mates and one more neighbour, in Brooklyn with no hours at all, so no benefit or level changes (apps/sandbox/seeds/s76_crews.py). They never sign in.
EXTRAS += [
    Person("priya", "Volunteer", "", "priya.patel@example.com", "Priya Patel", "US", "Brooklyn"),
    Person("marco", "Volunteer", "", "marco.silva@example.com", "Marco Silva", "US", "Brooklyn"),
    Person("tess", "Volunteer", "", "tess.tran@example.com", "Tess Tran", "US", "Brooklyn"),
]

# SO2: Remy's two fellow volunteers and the owner of Austin Neighbors Closet, a made-up nonprofit in Austin (in no launch metro, so no thermometer or metro number moves); each volunteer has three hours verified on one made-up day, under the eight that make a member Active (apps/sandbox/seeds/s78_belonging.py).
EXTRAS += [
    Person("ines", "Volunteer", "", "ines.ortiz@example.com", "Ines Ortiz", "US", "Austin"),
    Person("omar", "Volunteer", "", "omar.haddad@example.com", "Omar Haddad", "US", "Austin"),
    Person(
        "ada",
        "Closet owner",
        "",
        "ada.closet@example.com",
        "Ada Closet",
        "US",
        "Austin",
        start="nonprofit",
    ),
]

# GM2: twelve neighbours in Brooklyn whose verified hours fill the New York thermometer (apps/sandbox/seeds/s79_goals.py). They never sign in.
EXTRAS += [
    Person(
        f"goalwalker{n:02d}",
        "Volunteer",
        "",
        f"goal.walker{n:02d}@example.com",
        f"Goal Walker {n:02d}",
        "US",
        "Brooklyn",
    )
    for n in range(1, 13)
]

BY_KEY = {p.key: p for p in [*PEOPLE, *EXTRAS]}
