"""Seed: more businesses and offers for the offers wall (G4): four American shops and two more Israeli ones, of different kinds, one with a very long name and one with long terms, one offer that has not started and one waiting for staff. The first day's units of the live ones are released so the wall has chips before the Clock runs; Dana, the Israeli volunteer, gets enough verified hours to be Active."""

from decimal import Decimal

from apps.benefits import engine, inventory
from apps.benefits.models import Offer
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.sandbox.seeds.s10_world import IL, US
from apps.sandbox.seeds.s40_activity import hours

LONG_TERMS = (
    "Valid on one shop of up to 60 dollars of groceries and bread, once for each member. Show your "
    "Better Volunteer offer at the till before the cashier starts the sale. The discount does not "
    "apply to gift cards, alcohol, tobacco, newspapers or anything already on sale. It cannot be "
    "combined with another offer or with the cooperative's own member discount. We may ask you to "
    "show a photo ID. If an item is out of stock we will gladly order it for you. Made-up terms."
)
SHOPS = [  # (owner key, place, name, summary)
    ("rita", US, "Corner Bookshop", "New and used books, with a thank-you for volunteers."),
    ("rita", US, "Lakeside Inn", "A small inn by the water."),
    (
        "rita",
        US,
        "Riverbend Community Wholefoods and Bakery Cooperative",
        "Groceries and bread, owned by the neighbourhood.",
    ),
    ("rita", US, "Bike Fix", "Repairs for every bike."),
    ("aviv", IL, "מאפיית הנמל", "לחם ומאפים טריים."),
    ("aviv", IL, "חנות הספרים של רוני", "ספרים חדשים ומשומשים."),
]
OFFERS = [  # (business, title, kind, units, value, terms, lowest level, categories, first day, last day, approved)
    (
        "Corner Bookshop",
        "A free paperback of your choice",
        "item",
        40,
        "12.00",
        "One paperback from the bargain shelf, one for each visit. Made-up terms.",
        0,
        ["culture"],
        -4,
        30,
        True,
    ),
    (
        "Lakeside Inn",
        "A free room night, Sunday to Thursday",
        "room_night",
        6,
        "120.00",
        "Valid Sunday to Thursday nights, subject to availability. Breakfast is not included. Book by phone and say you are a Better Volunteer. Not transferable. Made-up terms.",
        4,
        ["other"],
        -4,
        30,
        True,
    ),
    (
        "Riverbend Community Wholefoods and Bakery Cooperative",
        "10% off your whole shop",
        "discount",
        60,
        "9.00",
        LONG_TERMS,
        0,
        ["grocery"],
        -4,
        30,
        True,
    ),
    (
        "Bike Fix",
        "Free tyre check and chain oil",
        "service",
        20,
        "15.00",
        "Ten minutes at the stand, no appointment. Made-up terms.",
        0,
        ["services"],
        -4,
        30,
        True,
    ),
    (
        "Bike Fix",
        "Spring tune-up",
        "service",
        10,
        "45.00",
        "A full tune-up in March. Made-up terms: this offer has not started, so it is not on the wall yet.",
        0,
        ["services"],
        40,
        70,
        True,
    ),
    (
        "Corner Bookshop",
        "A 25 dollar gift card for a book",
        "gift_card",
        4,
        "25.00",
        "Made-up terms: waiting for staff. Gift cards stay hidden until the yearly cap is set.",
        0,
        ["culture"],
        0,
        30,
        False,
    ),
    (
        "מאפיית הנמל",
        "מאפה חינם לבחירתך",
        "item",
        30,
        "14.00",
        "מאפה אחד בכל ביקור. תנאים לדוגמה.",
        0,
        ["food"],
        -4,
        30,
        True,
    ),
    (
        "חנות הספרים של רוני",
        "ספר חינם מהמדף המוזל",
        "item",
        20,
        "40.00",
        "ספר אחד לכל מתנדב. תנאים לדוגמה.",
        0,
        ["culture"],
        -4,
        30,
        True,
    ),
]


@seed("benefits wall: shops, offers and an Active Israeli volunteer", order=62)
def wall_data():
    staff = helpers.user("staff")
    shops = {}
    for owner_key, place, name, summary in SHOPS:
        shops[name] = (
            helpers.org(owner_key, "business", name, place["country"], place["city"], summary),
            place,
            owner_key,
        )
    for name, title, kind, units, value, terms, level, kinds, first, last, approved in OFFERS:
        business, place, owner_key = shops[name]
        if Offer.objects.filter(business=business, title=title).exists():
            continue
        owner = helpers.user(owner_key)
        offer = inventory.create(
            owner,
            business,
            kind=kind,
            title=title,
            terms=terms,
            units=units,
            value_per_unit=Decimal(value),
            min_level=level,
            categories=kinds,
            starts_at=helpers.at(first, 8, place["tz"]),
            ends_at=helpers.at(last, 20, place["tz"]),
            use_by=helpers.at(last + 16, 20, place["tz"]),
        )
        inventory.submit(owner, offer)
        if approved:
            inventory.approve(staff, offer)
    # The first day's units of every live offer, so the wall has chips before the Clock runs (one release a day: a second run adds nothing).
    for offer in Offer.objects.filter(
        business__in=[s[0] for s in shops.values()], state="approved"
    ):
        engine.release(offer)
    il_food = Organization.objects.get(name="בנק המזון תל אביב")
    hours(helpers.user("dana"), il_food, 2, 180, 7, 21, "מיון תרומות", helpers.user("yael"))
