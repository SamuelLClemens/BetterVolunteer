"""Which rows move: every model has a place (a new model cannot be forgotten silently), parents come before children, and the selection takes the country's rows and the members and pictures they touch, nothing else."""

from apps.countrysplit import databases, plan
from apps.countrysplit.tests import world

SRC = databases.SOURCE
KINDS = {"system", "global", "held", "user", "image", "register", "country", "anchored", "owned"}


def test_no_model_is_left_without_a_rule():
    found = plan.specs()
    assert [k for k, s in found.items() if s.kind not in KINDS] == []


def test_a_model_with_a_country_or_market_column_is_a_root():
    for label, spec in plan.specs().items():
        names = {f.name for f in spec.model._meta.concrete_fields}
        if label == plan.USER or spec.kind in {"register", "system", "global", "held"}:
            continue
        if names & set(plan.COLUMNS):
            assert spec.kind == "country", label


def test_key_models_have_the_expected_kind():
    kinds = {k: s.kind for k, s in plan.specs().items()}
    assert kinds["hours.hourentry"] == "anchored"
    assert kinds["events.signup"] == "anchored"
    assert kinds["levels.card"] == "owned"
    assert kinds["social.follow"] == "owned"
    assert kinds["orgs.organization"] == "country"
    assert kinds["orgs.claimdocument"] == "held"
    assert kinds["media.image"] == "image"


def test_parents_come_before_their_children():
    found = plan.specs()
    order = plan.copy_order(found)
    for label in order:
        for link in found[label].links:
            assert order.index(link.target) < order.index(label), (label, link.target)


def test_every_copied_model_is_in_the_order_and_the_rest_are_named():
    found = plan.specs()
    order = set(plan.copy_order(found))
    assert order == {k for k, s in found.items() if s.copied}
    assert set(plan.GLOBAL) | set(plan.HELD) <= set(found)


def test_selection_takes_the_countrys_rows_and_the_people_they_touch(pair):
    pair.build(SRC)
    people = world.make()
    pair.build(None)
    selection = plan.select(SRC, "IL")
    ids = selection.ids
    assert people.il.org.pk in ids["orgs.organization"]
    assert people.us.org.pk not in ids["orgs.organization"]
    assert people.il.day.pk in ids["events.event"] and people.us.day.pk not in ids["events.event"]
    assert {people.il.user.pk, people.only.pk, people.lonely.pk} <= ids["accounts.user"]
    assert people.visitor.pk in ids["accounts.user"]  # joined an Israeli day: pulled in
    assert people.us.org.pk not in ids["orgs.organization"]
    assert len(ids["media.image"]) == 2  # a member's photo and a banner nobody owns
    assert selection.mixed["social.follow"] == 1
    assert {people.il.user.pk, people.visitor.pk, people.only.pk} <= selection.dual
    assert people.lonely.pk not in selection.dual
    assert selection.unclassified == []
