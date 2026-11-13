"""FD1: the saved search ("Tell me when one appears") and its digest: capped (one per search per day or week, two a day to one member, five titles), unsubscribable by one click without signing in, and kept to its own country."""

from datetime import timedelta

import pytest
from django.core import mail
from django.http import QueryDict
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.nearme.find import digest, saved
from apps.nearme.find.filters import Find
from apps.nearme.models import SavedSearch
from apps.notify.models import Notice

from .fd1 import at, day

pytestmark = pytest.mark.django_db
Z = "America/Chicago"


@pytest.fixture
def member(django_user_model):
    return django_user_model.objects.create_user("vera@example.com", display_name="Vera")


def keep(user, query="cause=food", market="US", cadence="daily", ago=2):
    """A saved search whose last check was `ago` days ago."""
    return SavedSearch.objects.create(
        user=user, country=market, query=query, cadence=cadence,
        last_checked_at=timezone.now() - timedelta(days=ago),
    )  # fmt: skip


def test_saving_needs_a_login_and_keeps_only_the_filters(client, member, cities, on):
    client.cookies["bv_market"] = "US"
    url = reverse("nearme:find_save")
    assert "login" in client.post(url, {"cause": "food"})["Location"]
    client.force_login(member)
    response = client.post(
        url,
        {"tab": "opportunities", "cause": "food", "lat": "30.1", "cadence": "daily", "page": "2"},
    )
    assert response["Location"] == reverse("nearme:find_mine")
    one = SavedSearch.objects.get()
    assert one.query == "cause=food" and one.cadence == "daily" and one.country == "US"
    client.post(
        url, {"cause": "food", "cadence": "weekly"}
    )  # the same filters: one row, new cadence
    assert SavedSearch.objects.count() == 1 and SavedSearch.objects.get().cadence == "weekly"


def test_a_member_keeps_at_most_five_searches(client, member, cities, on):
    client.force_login(member)
    client.cookies["bv_market"] = "US"
    for slug in ("food", "animals", "education", "environment", "health", "seniors"):
        client.post(reverse("nearme:find_save"), {"cause": slug})
    assert SavedSearch.objects.filter(user=member).count() == 5


def test_a_digest_lists_only_new_matching_opportunities_and_only_once(
    member, cities, on, django_capture_on_commit_callbacks
):
    keep(member)
    day(
        cities["austin"], "Old food day", ["food"], starts_at=at(Z, 6, 10)
    ).__class__.objects.update(created_at=timezone.now() - timedelta(days=5))
    day(cities["austin"], "New food day", ["food"], starts_at=at(Z, 6, 11))
    day(cities["austin"], "New animal day", ["animals"], starts_at=at(Z, 6, 12))
    with django_capture_on_commit_callbacks(execute=True):
        assert digest.send_due() == 1
    notice = Notice.objects.get(kind="find_digest")
    assert notice.facts["count"] == 1 and notice.facts["titles"] == ["New food day"]
    assert digest.send_due() == 0  # checked just now: nothing is due again
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert "/find/s/" in sent.body and "/stop/" in sent.body
    assert sent.extra_headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_nothing_new_sends_nothing_and_moves_the_check(member, cities, on):
    search = keep(member)
    assert digest.send_due() == 0
    search.refresh_from_db()
    assert search.last_checked_at > timezone.now() - timedelta(minutes=1)
    assert not Notice.objects.filter(kind="find_digest").exists()


def test_a_member_gets_at_most_two_digests_a_day_and_the_rest_wait(member, cities, on):
    day(cities["austin"], "A food day", ["food"], starts_at=at(Z, 6, 10))
    for slug in ("food", "cause=food&dow=weekend", "dow=weekend"):
        keep(member, slug if "=" in slug else f"cause={slug}")
    assert digest.send_due() == 2
    assert Notice.objects.filter(kind="find_digest").count() == 2
    waiting = SavedSearch.objects.filter(last_checked_at__lt=timezone.now() - timedelta(days=1))
    assert waiting.count() == 1  # not moved: tomorrow what is new is still new
    assert digest.send_due() == 0


def test_the_list_is_cut_to_five_titles_but_says_how_many(member, cities, on):
    keep(member, query="")
    for n in range(8):
        day(cities["austin"], f"Day {n}", ["food"], starts_at=at(Z, 6, 8 + n))
    digest.send_due()
    facts = Notice.objects.get().facts
    assert facts["count"] == 8 and len(facts["titles"]) == 5


def test_weekly_waits_a_week(member, cities, on):
    keep(member, cadence="weekly", ago=3)
    day(cities["austin"], "A food day", ["food"], starts_at=at(Z, 6, 10))
    assert digest.send_due() == 0
    SavedSearch.objects.update(last_checked_at=timezone.now() - timedelta(days=8))
    assert digest.send_due() == 1


def test_one_click_stops_it_without_signing_in_and_a_get_only_asks(member, cities, on):
    search = keep(member)
    anonymous = Client()
    url = reverse("nearme:find_stop", kwargs={"token": search.token})
    page = anonymous.get(url)
    assert page.status_code == 200 and "Stop these emails" in page.content.decode()
    search.refresh_from_db()
    assert search.active  # a mail scanner opening the link did not stop it
    assert anonymous.post(url).status_code == 200
    search.refresh_from_db()
    assert not search.active
    day(cities["austin"], "A food day", ["food"], starts_at=at(Z, 6, 10))
    assert digest.send_due() == 0  # stopped: no digest
    assert (
        Client(enforce_csrf_checks=True).post(url).status_code == 200
    )  # List-Unsubscribe-Post carries no token
    assert anonymous.get(reverse("nearme:find_stop", kwargs={"token": "nope"})).status_code == 404


def test_the_member_can_change_switch_off_and_remove(client, member, cities, on):
    search = keep(member)
    client.force_login(member)
    client.cookies["bv_market"] = "US"
    client.post(
        reverse("nearme:find_mine"), {"id": search.pk, "action": "cadence", "cadence": "weekly"}
    )
    search.refresh_from_db()
    assert search.cadence == "weekly"
    client.post(reverse("nearme:find_mine"), {"id": search.pk, "action": "off"})
    search.refresh_from_db()
    assert not search.active
    page = client.get(reverse("nearme:find_mine")).content.decode()
    assert "Switched off" in page
    client.post(reverse("nearme:find_mine"), {"id": search.pk, "action": "remove"})
    assert not SavedSearch.objects.exists()


def test_nobody_else_can_change_a_search(client, member, django_user_model, cities, on):
    search = keep(member)
    client.force_login(django_user_model.objects.create_user("wes@example.com"))
    client.cookies["bv_market"] = "US"
    assert (
        client.post(reverse("nearme:find_mine"), {"id": search.pk, "action": "remove"}).status_code
        == 404
    )
    assert SavedSearch.objects.count() == 1


def test_the_digest_follows_the_searchs_own_country_and_an_instance_hides_the_other(
    member, cities, on, settings
):
    keep(member, market="IL", query="")
    day(cities["austin"], "A US day", ["food"], starts_at=at(Z, 6, 10))
    assert digest.send_due() == 0  # the Israeli search sees no US day
    settings.BV_COUNTRY = "US"
    token = SavedSearch.objects.get().token
    assert Client().get(reverse("nearme:find_open", kwargs={"token": token})).status_code == 404


def test_find_reads_the_saved_filters_back(member):
    find = Find(QueryDict("cause=food&cause=animals&near=Austin&dow=weekend"), "US")
    assert find.canonical() == "cause=food&cause=animals&near=Austin&dow=weekend"
    assert saved.address(keep(member, query=find.canonical())).startswith(
        "?tab=opportunities&cause=food"
    )


def test_saved_searches_are_in_the_data_export_and_go_with_the_account(member):
    from apps.accounts import services as accounts

    keep(member, query="cause=food")
    rows = accounts.export_data(member)["saved_searches"]
    assert rows == [
        {
            "country": "US", "filters": "cause=food", "cadence": "daily",
            "created": rows[0]["created"], "last_sent": None, "stopped": None,
        }
    ]  # fmt: skip
    member.delete()
    assert not SavedSearch.objects.exists()
