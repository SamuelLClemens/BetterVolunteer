"""Seed: the business page, directory, tiers and sticker (BZ1): the shops of the offers wall take the pledge, some get a made-up logo, banner and contact, three more shops stand in launch metros (Brooklyn and Chicago), and the neighbours who used the discount make a Supporter, a Partner and a Champion. Sunrise Cafe, Bea's business, is left bare so the test lines add its logo, banner, contact and sticker."""

import io
from datetime import timedelta

from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from apps.media import services as media
from apps.orgs.models import Organization
from apps.rewards.catalog import base
from apps.rewards.models import Pledge, Redemption
from apps.sandbox import helpers
from apps.sandbox.people import NEIGHBOURS
from apps.sandbox.registry import seed

NEW_SHOPS = [  # (owner key, name, city, summary)
    ("rita", "Brooklyn Bagel Works", "Brooklyn, NY", "Bagels baked all morning."),
    ("rita", "Harbor Books", "Brooklyn, NY", "A small bookshop by the water."),
    ("rita", "Windy City Pizza", "Chicago, IL", "Deep dish and thin crust."),
]
PLEDGES = {  # name: (category, address, latitude, longitude, days since the pledge was taken, neighbours who used it)
    "Corner Bookshop": (
        "culture",
        "14 Congress Avenue, Austin",
        "30.268500",
        "-97.742000",
        400,
        30,
    ),
    "Lakeside Inn": ("other", "2 Lake Shore Drive, Austin", "30.262000", "-97.760000", 20, 0),
    "Riverbend Community Wholefoods and Bakery Cooperative": (
        "grocery",
        "88 River Road, Austin",
        "30.255000",
        "-97.730000",
        5,
        0,
    ),
    "Bike Fix": ("services", "7 Cedar Street, Austin", "30.275000", "-97.738000", 120, 10),
    "מאפיית הנמל": ("food", "נמל תל אביב 8, תל אביב", "32.099000", "34.774000", 40, 0),
    "חנות הספרים של רוני": ("culture", "אלנבי 80, תל אביב", "32.069000", "34.770000", 15, 0),
    "Brooklyn Bagel Works": (
        "food",
        "120 Bedford Avenue, Brooklyn",
        "40.718000",
        "-73.957000",
        130,
        10,
    ),
    "Harbor Books": ("culture", "45 Water Street, Brooklyn", "40.703000", "-73.990000", 10, 0),
    "Windy City Pizza": ("food", "300 State Street, Chicago", "41.882000", "-87.627000", 2, 0),
}
DRESS = {  # name: (logo, banner, colour index): the rest keep the round letter
    "Corner Bookshop": (True, True, 0),
    "Lakeside Inn": (True, False, 1),
    "Bike Fix": (True, False, 2),
    "חנות הספרים של רוני": (True, True, 3),
    "Brooklyn Bagel Works": (True, True, 4),
    "Harbor Books": (True, False, 1),
}
COLOURS = [(190, 70, 60), (40, 105, 160), (50, 135, 90), (140, 85, 165), (215, 145, 40)]
PHONE = {"US": "+1 512 555 0142", "IL": "+972 3 555 0142"}


def _jpeg(image):
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()


def _picture(letter, colour, size):
    """A made-up picture: a coloured field with the first letter large in white (a circle when the letter is not Latin, which the plain font cannot draw)."""
    image = Image.new("RGB", size, colour)
    draw = ImageDraw.Draw(image)
    width, height = size
    if letter.isascii():
        font = ImageFont.load_default(size=int(height * 0.6))
        draw.text((width / 2, height / 2), letter, fill="white", font=font, anchor="mm")
    else:
        reach = height * 0.25
        draw.ellipse(
            (width / 2 - reach, height / 2 - reach, width / 2 + reach, height / 2 + reach),
            fill="white",
        )
    return _jpeg(image)


def _neighbours(count):
    """The first `count` neighbours: the supporting cast of apps/sandbox/people.py, made-up people at example.com."""
    if count > NEIGHBOURS:
        raise ValueError("add neighbours to apps/sandbox/people.py")
    return [helpers.user(f"neighbour{number:02d}") for number in range(1, count + 1)]


def _pledge(business, spec):
    category, address, latitude, longitude, days, _uses = spec
    owner = business.memberships.filter(role="owner").first().user
    pledge, made = Pledge.objects.get_or_create(
        org=business,
        defaults={
            "category": category,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "discount_percent": base().discount,
            "accepted_by": owner,
        },
    )
    if made:  # the age of a pledge is what the tiers read
        Pledge.objects.filter(pk=pledge.pk).update(
            accepted_at=timezone.now() - timedelta(days=days)
        )
        pledge.refresh_from_db()
    return pledge


def _dress(business, logo, banner, colour):
    letter = business.name.strip()[:1]
    pictures = media.enabled()  # off on the online test site until it has an image bucket (SB1b)
    if pictures and logo and business.logo_id is None:
        business.logo = media.accept_import(
            _picture(letter, COLOURS[colour], (400, 400)), "biz_logo", 512
        )
    if pictures and banner and business.banner_id is None:
        business.banner = media.accept_import(
            _picture(letter, COLOURS[colour], (1600, 533)), "biz_banner", 1600
        )
    business.contact_email = f"hello@{business.slug}.example.com"
    business.contact_phone = PHONE[business.country]
    business.save()


@seed("business page: pledges, logos, tiers", order=66)
def business_pages():
    for owner_key, name, city, summary in NEW_SHOPS:
        helpers.org(owner_key, "business", name, "US", city, summary)
    neighbours = _neighbours(max(spec[5] for spec in PLEDGES.values()))
    for name, spec in PLEDGES.items():
        business = Organization.objects.get(name=name, kind="business")
        pledge = _pledge(business, spec)
        for neighbour in neighbours[: spec[5]]:
            Redemption.objects.get_or_create(
                pledge=pledge,
                user=neighbour,
                token_issued=1,
                defaults={"discount_percent": pledge.discount_percent},
            )
        if name in DRESS:
            _dress(business, *DRESS[name])
