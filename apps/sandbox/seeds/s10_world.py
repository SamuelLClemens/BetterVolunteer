"""Seed: the nonprofits, businesses and volunteer days of both countries (the Israeli ones in Hebrew), with roles, causes and a past day each."""

from apps.events.models import Event, EventCause, Role
from apps.sandbox import helpers
from apps.sandbox.registry import seed

US = {
    "tz": "America/Chicago",
    "country": "US",
    "city": "Austin",
    "lat": "30.2672",
    "lng": "-97.7431",
}
IL = {
    "tz": "Asia/Jerusalem",
    "country": "IL",
    "city": "Tel Aviv",
    "lat": "32.0853",
    "lng": "34.7818",
}
HAIFA = {
    "tz": "Asia/Jerusalem",
    "country": "IL",
    "city": "Haifa",
    "lat": "32.7940",
    "lng": "34.9896",
}

# (owner, kind, name, place, summary, description)
ORGS = [
    (
        "coordinator",
        "nonprofit",
        "Harvest Table Food Bank",
        US,
        "Groceries and hot meals for neighbours.",
        "A made-up food bank. It sorts donations, packs boxes and serves lunch every weekday.",
    ),
    (
        "gus",
        "nonprofit",
        "Riverside Garden Collective",
        US,
        "Community gardens and tree planting.",
        "A made-up garden group that plants, waters and shares what grows.",
    ),
    (
        "lead",
        "nonprofit",
        "Open Doors Careers",
        US,
        "Job coaching for people starting over.",
        "A made-up employer that trains coaches and posts paid openings.",
    ),
    (
        "business",
        "business",
        "Sunrise Cafe",
        US,
        "Coffee, bread and a discount for volunteers.",
        "A made-up cafe that thanks volunteers.",
    ),
    (
        "yael",
        "nonprofit",
        "בנק המזון תל אביב",
        IL,
        "מזון ומנות חמות לשכנים.",
        "בנק מזון לדוגמה: ממיינים תרומות ואורזים סלים.",
    ),
    (
        "noam",
        "nonprofit",
        "Haifa Seaside Cleanup",
        HAIFA,
        "Keeping the shore clean.",
        "A made-up group that cleans beaches on weekends.",
    ),
    ("aviv", "business", "קפה אביב", IL, "קפה ולחם עם הנחה למתנדבים.", "בית קפה לדוגמה."),
]

# (org name, title, days ahead, hour, hours long, need, causes, capacity, roles [(name, spots, min_age)])
DAYS = [
    (
        "Harvest Table Food Bank",
        "Sort and pack donations",
        3,
        9,
        3,
        "general",
        ["food"],
        12,
        [("Sorter", 8, None), ("Box packer", 4, None)],
    ),
    (
        "Harvest Table Food Bank",
        "Serve lunch",
        6,
        11,
        3,
        "people",
        ["food", "housing"],
        6,
        [("Server", 6, None)],
    ),
    (
        "Harvest Table Food Bank",
        "Packed 300 boxes (past day)",
        -5,
        9,
        4,
        "general",
        ["food"],
        20,
        [],
    ),
    (
        "Riverside Garden Collective",
        "Plant the spring beds",
        4,
        8,
        4,
        "physical",
        ["environment"],
        15,
        [("Planter", 10, None), ("Watering crew", 5, None)],
    ),
    (
        "Riverside Garden Collective",
        "Tree walk and weeding (past day)",
        -9,
        8,
        3,
        "physical",
        ["environment"],
        15,
        [],
    ),
    (
        "Open Doors Careers",
        "Mock interviews for job seekers",
        7,
        14,
        3,
        "skills",
        ["education"],
        8,
        [("Interviewer", 8, None)],
    ),
    (
        "בנק המזון תל אביב",
        "מיון תרומות ואריזת סלים",
        3,
        9,
        3,
        "general",
        ["food"],
        12,
        [("ממיין", 8, None)],
    ),
    ("בנק המזון תל אביב", "חלוקת ארוחות חמות", 8, 12, 3, "people", ["food"], 8, []),
    ("בנק המזון תל אביב", "אריזת סלים (יום שעבר)", -6, 9, 3, "general", ["food"], 12, []),
    (
        "Haifa Seaside Cleanup",
        "Beach cleanup",
        5,
        7,
        3,
        "physical",
        ["environment"],
        30,
        [("Collector", 30, None)],
    ),
]


def place_of(name):
    return next(o[3] for o in ORGS if o[2] == name)


@seed("world: organizations and volunteer days", order=10)
def world():
    orgs = {}
    for owner, kind, name, place, summary, description in ORGS:
        orgs[name] = helpers.org(
            owner,
            kind,
            name,
            place["country"],
            place["city"],
            summary,
            description,
        )
    for org_name, title, ahead, hour, length, need, causes, capacity, roles in DAYS:
        org, place = orgs[org_name], place_of(org_name)
        starts = helpers.at(ahead, hour, place["tz"])
        event, _made = Event.objects.update_or_create(
            org=org,
            title=title,
            defaults={
                "description": "A made-up volunteer day for testing.",
                "need": need,
                "starts_at": starts,
                "ends_at": helpers.at(ahead, hour + length, place["tz"]),
                "timezone": place["tz"],
                "venue_name": f"{org_name} hall",
                "address": "1 Test Street",
                "city": place["city"],
                "country": place["country"],
                "latitude": place["lat"],
                "longitude": place["lng"],
                "capacity": capacity,
                "status": "published",
                "created_by": org.memberships.first().user,
            },
        )
        for cause in causes:
            EventCause.objects.get_or_create(event=event, cause=cause)
        for position, (role, spots, min_age) in enumerate(roles):
            Role.objects.update_or_create(
                event=event,
                name=role,
                defaults={"spots": spots, "min_age": min_age, "position": position},
            )
