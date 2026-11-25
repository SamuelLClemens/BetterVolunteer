"""Seed: Get help (NP3): the made-up nonprofits list services (food, benefits forms, garden plots, job coaching in Austin, which is in no listed metro; a pantry, a tenant clinic and a listening circle in Brooklyn, which is in the New York area; hot meals and food baskets in Tel Aviv, in Hebrew), one row copied from public sources and one not changed for 400 days. No volunteer gets an hour and no offer is touched, so the Clock's results stay as they were."""

from datetime import timedelta

from django.utils import timezone

from apps.gethelp.models import HelpService
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed

BROOKLYN = "Brooklyn Neighbors Pantry"
OLD = ("Tenant rights clinic", BROOKLYN)  # the one row left unchanged for 400 days
DEFAULTS = {
    "eligibility": "",
    "languages": [],
    "access": [],
    "phone": "",
    "email": "",
    "website": "",
    "how_to_reach": "",
    "source": "nonprofit",
    "source_url": "",
}
SERVICES = {
    "Harvest Table Food Bank": [
        {
            "name": "Weekday groceries",
            "need": "food",
            "summary": "Free groceries for your household, packed while you wait.",
            "eligibility": "Anyone who lives in the county.",
            "languages": ["en", "es"],
            "access": ["wheelchair", "transit"],
            "phone": "(512) 555-0142",
            "website": "https://harvest-table.example.org/groceries",
            "how_to_reach": "Monday to Friday, 9 to 12. No appointment.",
        },
        {
            "name": "Hot lunch",
            "need": "food",
            "summary": "A hot lunch every weekday at noon.",
            "languages": ["en"],
            "access": ["wheelchair"],
            "phone": "(512) 555-0142",
            "how_to_reach": "Weekdays at 12. Just come.",
        },
        {
            "name": "Help with benefits forms",
            "need": "money",
            "summary": "A volunteer helps you fill in food and benefits forms.",
            "eligibility": "Bring any letters you have.",
            "languages": ["en", "es"],
            "access": ["quiet"],
            "email": "forms@harvest-table.example.org",
            "how_to_reach": "Thursdays 1 to 4. Write first.",
        },
    ],
    "Riverside Garden Collective": [
        {
            "name": "Garden plots for families",
            "need": "food",
            "summary": "Grow your own vegetables in a shared garden plot.",
            "eligibility": "Families who live nearby.",
            "languages": ["en"],
            "access": ["transit"],
            "email": "plots@riverside-garden.example.org",
            "how_to_reach": "Ask for a plot by email.",
            "source": "public",  # copied by staff from the nonprofit's own website
            "source_url": "https://riverside-garden.example.org/plots",
        },
    ],
    "Open Doors Careers": [
        {
            "name": "Job coaching",
            "need": "work",
            "summary": "One-to-one coaching for people starting over: resumes, interviews and applications.",
            "languages": ["en", "es"],
            "access": ["remote"],
            "email": "coaching@opendoors.example.org",
            "how_to_reach": "Book a call by email.",
        },
    ],
    BROOKLYN: [
        {
            "name": "Community pantry",
            "need": "food",
            "summary": "Groceries for neighbours every Saturday morning.",
            "eligibility": "Anyone who lives in Brooklyn.",
            "languages": ["en", "es", "ht"],
            "access": ["wheelchair", "transit"],
            "phone": "(718) 555-0123",
            "website": "https://brooklyn-pantry.example.org/",
            "how_to_reach": "Saturdays 9 to 12.",
        },
        {
            "name": "Tenant rights clinic",
            "need": "legal",
            "summary": "Advice on rent, repairs and evictions from volunteer lawyers.",
            "languages": ["en", "es"],
            "access": ["interpreter", "remote"],
            "phone": "(718) 555-0155",
            "how_to_reach": "Call to book a time.",
        },
        {
            "name": "Peer listening circle",
            "need": "mental_health",
            "summary": "A weekly circle where neighbours talk and listen. No sign-up.",
            "languages": ["en"],
            "access": ["quiet"],
            "how_to_reach": "Wednesdays at 7 pm.",
            "email": "circle@brooklyn-pantry.example.org",
        },
    ],
    "בנק המזון תל אביב": [
        {
            "name": "ארוחות חמות",
            "need": "food",
            "summary": "ארוחה חמה בכל יום חול.",
            "eligibility": "פתוח לכולם.",
            "languages": ["he", "ar", "ru"],
            "access": ["wheelchair"],
            "phone": "03-555-0123",
            "how_to_reach": "ימים א׳ עד ה׳, בין 12:00 ל־14:00.",
        },
        {
            "name": "סלי מזון",
            "need": "food",
            "summary": "סל מזון לבית, פעם בשבוע.",
            "eligibility": "תושבי תל אביב-יפו.",
            "languages": ["he", "en"],
            "access": ["transit"],
            "phone": "03-555-0188",
            "how_to_reach": "יש להתקשר מראש.",
        },
    ],
}


@seed("Get help: services on nonprofit pages", order=72)
def gethelp():
    helpers.org(
        "rosa",
        "nonprofit",
        BROOKLYN,
        "US",
        "Brooklyn, NY",
        "Groceries, legal help and a listening circle for neighbours.",
        "A made-up pantry in Brooklyn, in the New York area. It lists three services.",
    )
    for name, rows in SERVICES.items():
        nonprofit = Organization.objects.get(name=name, kind="nonprofit")
        for row in rows:
            fields = {**DEFAULTS, **row}
            HelpService.objects.update_or_create(
                org=nonprofit, name=fields.pop("name"), defaults=fields
            )
    HelpService.objects.filter(org__name=OLD[1], name=OLD[0]).update(
        updated_at=timezone.now() - timedelta(days=400)
    )
