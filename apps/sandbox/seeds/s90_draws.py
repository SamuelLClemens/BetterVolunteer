"""Seed: prize draws (BZ9). Corner Bookshop gives two made-up prizes by a draw. "A signed first edition" is open for ten more days with 12 neighbours entered (the count shows, Sam may enter). "A year of free coffee refills" closed yesterday with 12 entries (11 neighbours and Sam Seasoned) and was drawn by the published method: the made-up seed is chosen so round 1 falls on Sam, who may accept or decline. Neighbours never sign in; nobody gets an hour and no offer exists until Sam accepts. Skipped while winners_enabled is off."""

import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from apps.giving import config, draw, services
from apps.giving.draw_models import Draw, DrawEntry
from apps.giving.models import GivingPledge
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed

SHOP = "Corner Bookshop"
TERMS = "Made-up sample prize for testing the draw. Collect it at the counter."
OPEN = "A signed first edition"
DONE = "A year of free coffee refills"


def _pledge(shop, owner, staff, title):
    found = GivingPledge.objects.filter(organization=shop, title=title).first()
    if found:
        return found
    pledge = services.create(
        owner, shop, kind="item", title=title, terms=TERMS, units=1, audience="level_up",
        level=1, draw=True, ends_on=timezone.localdate() + timedelta(days=10),
    )  # fmt: skip
    services.submit(owner, pledge)
    services.approve(staff, pledge)
    return Draw.objects.get(pledge=pledge).pledge


def _enter(found, people, now):
    for person in people:
        DrawEntry.objects.get_or_create(draw=found, member=person, defaults={"entered_at": now})


def _drawn_for(found, winner, now):
    """Close the draw yesterday, then pick a made-up seed whose round 1 is the tester, so the page reads true by the published method."""
    order = list(found.entries.order_by("pk").values_list("member_id", flat=True))
    digest = draw.digest(order)
    while True:
        seed_value = secrets.token_bytes(32).hex()
        if draw.pick(seed_value, found.pk, 1, digest, order) == winner.pk:
            break
    found.seed = seed_value
    found.seed_commit = hashlib.sha256(seed_value.encode()).hexdigest()
    found.opens_at, found.closes_at = now - timedelta(days=11), now - timedelta(days=1)
    found.save(update_fields=["seed", "seed_commit", "opens_at", "closes_at"])
    draw.run(found, now - timedelta(days=1) + timedelta(minutes=1))


@seed("prize draws: one open, one drawn for Sam", order=90)
def draw_data():
    if not config.draw_kind_open("item"):
        return
    shop = Organization.objects.get(kind="business", name=SHOP)
    owner, staff, sam = helpers.user("rita"), helpers.user("staff"), helpers.user("seasoned")
    now = timezone.now()
    neighbours = [helpers.user(f"neighbour{n:02d}") for n in range(1, 13)]
    open_draw = _pledge(shop, owner, staff, OPEN).prize_draw
    _enter(open_draw, neighbours, now)
    done = _pledge(shop, owner, staff, DONE).prize_draw
    if done.state == "open":
        _enter(done, [*neighbours[:6], sam, *neighbours[6:11]], now)
        _drawn_for(done, sam, now)
