"""Following and going (SO2): a member follows an approved nonprofit and stops again; anything else looks like no page; the nonprofit never sees a follower; "going" is off by default, needs both people to have chosen it, counts only connections who are not blocked, shows a number and no names, and costs no query while its switch is off."""

import pytest
from django.urls import reverse

from apps.belonging import follows
from apps.belonging.models import OrgFollow
from apps.messaging.models import Block

from .conftest import connect, join_day, minor

pytestmark = pytest.mark.django_db


def post(client, name, **kwargs):
    return client.post(reverse(f"belonging:{name}", kwargs=kwargs.pop("args", {})), kwargs)


def test_every_address_is_a_404_while_following_is_off(client, volunteer, org):
    client.force_login(volunteer)
    assert client.get(reverse("belonging:following")).status_code == 404
    assert client.post(reverse("belonging:follow", kwargs={"org": org.slug})).status_code == 404
    assert client.post(reverse("belonging:unfollow", kwargs={"org": org.slug})).status_code == 404


def test_a_member_follows_and_stops(client, follows_on, volunteer, org):
    client.force_login(volunteer)
    done = client.post(
        reverse("belonging:follow", kwargs={"org": org.slug}),
        {"next": reverse("belonging:following")},
        follow=True,
    )
    assert OrgFollow.objects.filter(user=volunteer, org=org).count() == 1
    assert f"You follow {org.name}." in done.content.decode() and org.name in done.content.decode()
    client.post(reverse("belonging:follow", kwargs={"org": org.slug}))
    assert OrgFollow.objects.count() == 1  # twice changes nothing
    client.post(reverse("belonging:unfollow", kwargs={"org": org.slug}))
    assert not OrgFollow.objects.exists()


def test_the_page_comes_back_only_to_this_site(client, follows_on, volunteer, org):
    client.force_login(volunteer)
    address = reverse("belonging:follow", kwargs={"org": org.slug})
    away = client.post(address, {"next": "https://evil.example/steal"})
    assert away.status_code == 302 and away["Location"] == org.get_absolute_url()
    home = client.post(address, {"next": reverse("belonging:following")})
    assert home["Location"] == reverse("belonging:following")


def test_a_business_a_pending_nonprofit_and_an_unknown_slug_are_all_the_same_404(
    client, follows_on, volunteer, other_org, pending_org
):
    client.force_login(volunteer)
    for slug in (other_org.slug, pending_org.slug, "no-such-nonprofit"):
        assert client.post(reverse("belonging:follow", kwargs={"org": slug})).status_code == 404
    assert not OrgFollow.objects.exists()


def test_a_visitor_is_sent_to_log_in(client, follows_on, org):
    response = client.post(reverse("belonging:follow", kwargs={"org": org.slug}))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_a_minor_cannot_follow(client, follows_on, volunteer, org, monkeypatch):
    minor(monkeypatch, volunteer)
    client.force_login(volunteer)
    assert client.post(reverse("belonging:follow", kwargs={"org": org.slug})).status_code == 404


def test_the_follow_button_is_on_the_nonprofit_page_only_for_a_member_with_the_switch_on(
    client, follows_on, volunteer, org
):
    page = reverse("orgs:page", kwargs={"org": org.slug})
    assert (
        "belonging/follow" not in client.get(page).content.decode()
        and "Follow<" not in client.get(page).content.decode()
    )
    client.force_login(volunteer)
    body = client.get(page).content.decode()
    assert reverse("belonging:follow", kwargs={"org": org.slug}) in body
    OrgFollow.objects.create(user=volunteer, org=org)
    assert (
        reverse("belonging:unfollow", kwargs={"org": org.slug}) in client.get(page).content.decode()
    )


def test_the_team_never_sees_who_follows_it(client, follows_on, volunteer, owner, org):
    OrgFollow.objects.create(user=volunteer, org=org)
    client.force_login(owner)
    for name in ("orgs:dashboard", "orgs:team"):
        page = client.get(reverse(name, kwargs={"org": org.slug})).content.decode()
        assert "Vera" not in page and "follower" not in page.lower()


def test_the_following_page_lists_what_the_member_follows(client, follows_on, volunteer, org):
    OrgFollow.objects.create(user=volunteer, org=org)
    client.force_login(volunteer)
    page = client.get(reverse("belonging:following")).content.decode()
    assert org.name in page and "A nonprofit never sees who follows it" in page


# --- Going ---------------------------------------------------------------------------------------


@pytest.fixture
def pair(going_on, day, volunteer, second_volunteer):
    """Vera and Walt are connections and both signed up for the day."""
    connect(volunteer, second_volunteer)
    join_day(day, volunteer, second_volunteer)
    return day


def test_going_is_off_until_both_people_chose_it(pair, volunteer, second_volunteer):
    assert follows.going_count(volunteer, pair) == 0
    follows.set_going(second_volunteer, True)
    assert follows.going_count(volunteer, pair) == 0  # Vera has not chosen it
    follows.set_going(volunteer, True)
    assert follows.going_count(volunteer, pair) == 1
    follows.set_going(second_volunteer, False)
    assert follows.going_count(volunteer, pair) == 0


def test_only_connections_count_never_a_stranger_or_a_blocked_member(
    pair, volunteer, second_volunteer, third, fourth
):
    for person in (volunteer, second_volunteer, third, fourth):
        follows.set_going(person, True)
    join_day(pair, third, fourth)
    connect(volunteer, third)
    assert follows.going_count(volunteer, pair) == 2  # Walt and Xena; Yara is no connection
    Block.objects.create(blocker=third, blocked=volunteer)
    assert follows.going_count(volunteer, pair) == 1


def test_a_connection_not_signed_up_for_the_day_does_not_count(
    going_on, day, volunteer, second_volunteer
):
    connect(volunteer, second_volunteer)
    join_day(day, volunteer)
    for person in (volunteer, second_volunteer):
        follows.set_going(person, True)
    assert follows.going_count(volunteer, day) == 0


def test_nothing_passes_between_an_adult_and_a_minor(
    pair, volunteer, second_volunteer, monkeypatch
):
    for person in (volunteer, second_volunteer):
        follows.set_going(person, True)
    minor(monkeypatch, second_volunteer)
    assert follows.going_count(volunteer, pair) == 0


def test_going_off_costs_no_query(db, django_assert_num_queries, day, volunteer):
    with django_assert_num_queries(0):
        assert follows.going_count(volunteer, day) == 0


def test_the_day_page_says_how_many_connections_are_going_and_names_nobody(
    client, pair, volunteer, second_volunteer
):
    for person in (volunteer, second_volunteer):
        follows.set_going(person, True)
    client.force_login(volunteer)
    page = client.get(reverse("events:detail", kwargs={"pk": pair.pk})).content.decode()
    assert "1 of your connections is going to this day." in page and "Walt" not in page


def test_the_going_choice_is_changed_only_by_its_own_post(client, going_on, volunteer):
    client.force_login(volunteer)
    assert not follows.shows_going(volunteer)
    client.post(reverse("belonging:going"), {"show": "1"})
    assert follows.shows_going(volunteer)
    client.post(reverse("belonging:going"), {"show": "0"})
    assert not follows.shows_going(volunteer)
    assert client.get(reverse("belonging:going")).status_code == 405


# --- The market (M1) and an instance that serves one country (CS1) --------------------------------


@pytest.fixture
def israeli(db, django_user_model):
    """An approved nonprofit in Israel, beside the American one of the `org` fixture."""
    from apps.orgs import services as orgs  # noqa: PLC0415
    from apps.orgs.tests.conftest import DETAILS, make_user  # noqa: PLC0415

    made = orgs.register(
        make_user(django_user_model, "noam"),
        {**DETAILS, "name": "Haifa Food Bank", "country": "IL"},
    )
    orgs.review(made, "approved", None)
    return made


def test_the_following_page_lists_only_the_markets_nonprofits(
    client, follows_on, volunteer, org, israeli
):
    OrgFollow.objects.create(user=volunteer, org=org)
    OrgFollow.objects.create(user=volunteer, org=israeli)
    client.force_login(volunteer)
    client.cookies["bv_market"] = "US"
    us = client.get(reverse("belonging:following")).content.decode()
    assert org.name in us and israeli.name not in us
    client.cookies["bv_market"] = "IL"
    il = client.get(reverse("belonging:following")).content.decode()
    assert israeli.name in il and org.name not in il


def test_a_deploy_that_serves_one_country_cannot_follow_the_other_countrys_nonprofit(
    client, follows_on, volunteer, org, israeli, settings
):
    settings.BV_COUNTRY = "US"
    client.force_login(volunteer)
    assert client.post(reverse("belonging:follow", kwargs={"org": israeli.slug})).status_code == 404
    assert not OrgFollow.objects.exists()
    assert client.post(reverse("belonging:follow", kwargs={"org": org.slug})).status_code == 302
    assert OrgFollow.objects.filter(user=volunteer, org=org).exists()
