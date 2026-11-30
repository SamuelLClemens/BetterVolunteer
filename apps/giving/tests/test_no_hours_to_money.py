"""Rules 1 and 8 of BZ4 (PLAN item 561, owner ruling 554). Rule 1: no pledge of any kind turns volunteer hours into money: the feature's models, forms and templates have no hours field feeding an amount and never say "per hour". Rule 8, donation blindness: the claim engine, gate, ranking and tiers never read a pledge or a donation."""

import re
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError

from apps.giving import models, screen, services
from apps.giving.forms import PledgeForm

ROOT = Path(__file__).resolve().parents[3]
GIVING = ROOT / "apps" / "giving"
SCANNED = [*GIVING.glob("*.py"), *GIVING.glob("templates/giving/*.html")]
SCANNED = [path for path in SCANNED if path.name not in ("screen.py", "admin.py")]
HOURS_WORD = re.compile(r"(?<![A-Za-z])(hours?|hourly|hrs?|wages?|rates?)(?![A-Za-z])", re.I)
PER_HOUR = re.compile(
    r"per\s+(volunteer\s+)?(hour|hr)|an\s+hour|each\s+hour|every\s+hour|/\s*h(ou)?r\b", re.I
)
STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def offences(text, names_only=False):
    """Hours or rate words in code names (a string's words are ordinary prose) and per-hour wording anywhere but a comment."""
    found = [m.group(0) for m in PER_HOUR.finditer(text)]
    names = STRING.sub("", text) if not names_only else text
    return found + [m.group(0) for m in HOURS_WORD.finditer(names)]


def scan(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        text = re.sub(r"\{#.*?#\}", "", text, flags=re.S)
        code = " ".join(re.findall(r"\{[{%](.*?)[}%]\}", text, flags=re.S))
        return [m.group(0) for m in PER_HOUR.finditer(text)] + [
            m.group(0) for m in HOURS_WORD.finditer(STRING.sub("", code))
        ]
    text = re.sub(r"#[^\n]*", "", re.sub(r'"""(.*?)"""', "", text, flags=re.S))
    return offences(text)


def test_the_scanner_catches_what_it_should():
    assert offences("hours = models.IntegerField()")
    assert offences("rate_per_unit = 3")
    assert offences("We give $5 per hour.")
    assert offences("{{ pledge.hourly }}")
    assert not offences("total_minor = models.BigIntegerField()")


@pytest.mark.parametrize("path", SCANNED, ids=lambda p: p.name)
def test_no_file_of_the_feature_has_an_hours_field_or_per_hour_wording(path):
    found = scan(path)
    assert not found, f"{path.name}: {found} (PLAN item 561: no offer converts hours into money)"


def test_no_model_or_form_field_is_named_for_hours_or_a_rate():
    names = [
        f.name
        for model in (models.GivingPledge, models.PledgeLine)
        for f in model._meta.get_fields()
    ]
    names += list(PledgeForm.base_fields)
    assert not [n for n in names if offences(n)], names


def test_the_closed_list_of_kinds_has_no_cash_points_or_hours_kind():
    kinds = {key for key, _ in models.KINDS}
    assert kinds == {"item", "service", "gift_card", "discount_total", "donation"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "text",
    [
        "We give $20 per hour.",
        "One free coffee for every volunteer hour",
        "Paid at an hour rate",
        "5 points each",
        "Pay in bitcoin",
        "Cash per hr worked",
    ],
)
def test_a_pledge_that_ties_money_to_hours_is_refused_in_every_text_field(shop, shop_owner, text):
    for field in ("title", "terms"):
        values = {
            "kind": "item",
            "title": "A free shirt",
            "terms": "One per member.",
            "units": 5,
            field: text,
        }
        with pytest.raises(ValidationError):
            services.create(shop_owner, shop, **values)
    assert screen.refusal(text)


DONATION_BLIND = [
    ROOT / "apps" / "benefits" / name
    for name in (
        "engine.py",
        "gate.py",
        "ledger.py",
        "wall.py",
        "inventory.py",
        "pacing.py",
        "pool.py",
    )
] + [ROOT / "apps" / "bizpage" / "tiers.py", ROOT / "apps" / "bizpage" / "directory.py"]
READS = re.compile(r"apps\.giving|from apps import giving|GivingPledge|PledgeLine|giving_pledges")


def test_the_engine_gate_ranking_and_tiers_never_read_a_pledge():
    present = [path for path in DONATION_BLIND if path.exists()]
    assert len(present) >= 5
    assert not [p.name for p in present if READS.search(p.read_text(encoding="utf-8"))]


@pytest.mark.django_db
def test_an_approved_donation_changes_neither_the_tier_nor_the_directory(
    shop, shop_owner, staff_member, giving_on
):
    from apps.bizpage import directory, tiers

    before = (tiers.of(shop), directory.build("US"))
    donation = services.create(
        shop_owner, shop, kind="donation", title="Running costs", terms="t", total_minor=900_000
    )
    services.submit(shop_owner, donation)
    services.approve(staff_member, donation)
    assert (tiers.of(shop), directory.build("US")) == before
