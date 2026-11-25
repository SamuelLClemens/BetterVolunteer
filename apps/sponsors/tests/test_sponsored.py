"""Sponsored days and quests (BZ3): the rules staff meet when they record one, who may be shown a sponsor, which sponsors are live today, and what a business page lists."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.quests import minors
from apps.sponsors import sponsored
from apps.sponsors.models import AdFreeMembership, SponsoredItem

from .conftest import sponsor

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def item(business, kind="day", target=None, **fields):
    """An unsaved sponsored item, live unless the fields say otherwise."""
    values = {
        "business": business,
        "kind": kind,
        "starts_on": TODAY,
        "ends_on": TODAY,
        "host_agreed": True,
        "active": True,
    }
    values["event" if kind == "day" else "quest"] = target
    return SponsoredItem(**{**values, **fields})


def refused(thing):
    with pytest.raises(ValidationError) as caught:
        thing.full_clean()
    return caught.value.message_dict


def test_a_day_is_live_only_once_the_nonprofit_has_agreed(shop, org):
    day = make_day(org)
    assert "host_agreed" in refused(item(shop, "day", day, host_agreed=False))
    item(shop, "day", day).full_clean()
    item(
        shop, "day", day, host_agreed=False, active=False
    ).full_clean()  # a draft needs no tick yet


def test_a_day_in_another_country_than_the_business_is_refused(shop, org):
    assert "event" in refused(item(shop, "day", make_day(org, country="IL")))


def test_a_nonprofit_cannot_sponsor(org, other_org):
    assert "business" in refused(item(org, "day", make_day(other_org)))


def test_only_an_approved_business_can_be_live(pending_shop, org):
    assert "active" in refused(item(pending_shop, "day", make_day(org)))


@pytest.mark.parametrize(
    ("key", "fine"),
    [("giving-tuesday", True), ("teach", True), ("good-deeds-day", False), ("nonsense", False)],
)
def test_a_quest_must_exist_in_the_businesss_country(shop, key, fine):
    problems = {} if fine else {"quest"}
    try:
        item(shop, "quest", key).full_clean()
    except ValidationError as error:
        assert set(error.message_dict) == problems
    else:
        assert fine


def test_the_last_day_cannot_come_before_the_first(shop, org):
    assert "ends_on" in refused(item(shop, "day", make_day(org), ends_on=TODAY - timedelta(days=1)))


def test_a_stray_target_is_dropped_so_one_form_serves_both_kinds(shop, org):
    quest = item(shop, "quest", "teach", event=make_day(org))
    quest.full_clean()
    assert quest.event is None
    day = item(shop, "day", make_day(org), quest="teach")
    day.full_clean()
    assert day.quest == ""


def test_a_target_has_one_live_sponsor_and_the_database_agrees(shop, second_shop, org):
    day = make_day(org)
    sponsor(shop, "day", day)
    assert "active" in refused(item(second_shop, "day", day))
    with pytest.raises(IntegrityError), transaction.atomic():
        sponsor(second_shop, "day", day)  # past the form: the database refuses
    sponsor(shop, "quest", "teach")
    assert "active" in refused(item(second_shop, "quest", "teach"))


def test_the_database_refuses_an_item_without_its_target(shop):
    with pytest.raises(IntegrityError), transaction.atomic():
        sponsor(shop, "day", None)
    with pytest.raises(IntegrityError), transaction.atomic():
        sponsor(shop, "quest", "")


def test_a_sponsor_needs_its_own_switch_and_the_sponsored_slots_switch(sponsored_switch):
    sponsored_switch(sponsored_days_enabled=True)  # Sponsored slots off
    assert not sponsored.may_show(None, "day")
    sponsored_switch(ads_enabled=True)  # its own switch off
    assert not sponsored.may_show(None, "day")
    sponsored_switch(ads_enabled=True, sponsored_days_enabled=True)
    assert sponsored.may_show(None, "day") and not sponsored.may_show(None, "quest")


def test_the_sandbox_waives_only_the_slots_switch(sponsored_switch, settings):
    sponsored_switch(sponsored_days_enabled=True)
    settings.BV_SANDBOX = True
    assert sponsored.may_show(None, "day")
    sponsored_switch()  # its own switch still decides
    assert not sponsored.may_show(None, "day")


def test_a_minor_and_an_ad_free_member_are_never_shown_a_sponsor(
    both_on, django_user_model, monkeypatch
):
    adult, free, teen = (
        django_user_model.objects.create_user(f"{n}@example.com") for n in ("adult", "free", "teen")
    )
    AdFreeMembership.objects.create(user=free)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == teen.pk)
    assert sponsored.may_show(adult, "day") and sponsored.may_show(AnonymousUser(), "day")
    assert not sponsored.may_show(free, "day") and not sponsored.may_show(teen, "quest")
    ended = AdFreeMembership.objects.get(user=free)
    ended.ended_at = timezone.now()
    ended.save()
    assert sponsored.may_show(free, "day")  # an ended membership hides nothing


def test_only_a_live_sponsor_inside_its_dates_is_read(shop, second_shop, org, both_on):
    live, gone, early, quiet, waiting = (
        make_day(org, title=n) for n in ("live", "gone", "early", "quiet", "waiting")
    )
    sponsor(shop, "day", live)
    sponsor(shop, "day", gone, ends_on=TODAY - timedelta(days=1))
    sponsor(shop, "day", early, starts_on=TODAY + timedelta(days=1))
    sponsor(shop, "day", quiet, active=False)
    sponsor(shop, "day", waiting, host_agreed=False)
    assert set(sponsored.live("day", TODAY)) == {live.pk}


def test_a_business_not_approved_any_more_sponsors_nothing(shop, org, both_on):
    day = make_day(org)
    sponsor(shop, "day", day)
    shop.status = "pending"
    shop.save()
    assert sponsored.live("day", TODAY) == {}


def test_one_request_reads_the_live_sponsors_once(shop, org, both_on, django_assert_num_queries):
    day = make_day(org)
    sponsor(shop, "day", day)
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    with django_assert_num_queries(1):
        assert sponsored.for_day(request, day.pk).business == shop
        assert sponsored.for_day(request, day.pk + 1) is None


def test_while_off_nothing_is_read_at_all(shop, org, django_assert_num_queries):
    sponsor(shop, "day", make_day(org))
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    with django_assert_num_queries(0):
        assert (
            sponsored.for_day(request, 1) is None and sponsored.for_quest(request, "teach") is None
        )


def test_a_business_lists_what_it_sponsors_now(shop, org, both_on):
    coming, ended, cancelled = (make_day(org, title=n) for n in ("coming", "ended", "cancelled"))
    ended.starts_at, ended.ends_at = (
        timezone.now() - timedelta(days=2),
        timezone.now() - timedelta(days=1),
    )
    ended.save()
    cancelled.status = "cancelled"
    cancelled.save()
    for day in (coming, ended, cancelled):
        sponsor(shop, "day", day)
    sponsor(shop, "quest", "teach")
    sponsor(shop, "quest", "good-deeds-day", active=False)
    shown = sponsored.listing(shop, None)
    assert [day.title for day in shown["days"]] == ["coming"]
    assert [row[0] for row in shown["quests"]] == ["teach"]


def test_a_business_that_sponsors_nothing_lists_nothing(shop, both_on):
    assert sponsored.listing(shop, None) is None
