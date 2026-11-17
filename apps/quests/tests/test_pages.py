"""GM1 pages: signed-in only, a 404 while the switch is off, the causes form, the passport page, the member home card, the data export and account deletion."""

import pytest
from django.urls import reverse

from apps.accounts import services as accounts
from apps.quests import services
from apps.quests.models import MemberCause

from .conftest import TODAY, ago, day_of, hour

PAGES = ["quests:index", "quests:passport", "quests:causes", "quests:level_up"]


@pytest.mark.parametrize("name", PAGES)
def test_a_visitor_is_asked_to_log_in(client, name):
    response = client.get(reverse(name))
    assert response.status_code == 302 and "login" in response.url


@pytest.mark.parametrize("name", PAGES)
def test_every_page_is_a_404_while_the_feature_is_off(client, volunteer, set_quests, name):
    set_quests(enabled=False)
    client.force_login(volunteer)
    assert client.get(reverse(name)).status_code == 404


def test_the_member_pages_load_and_are_never_cached(client, volunteer):
    client.force_login(volunteer)
    for name in ("quests:index", "quests:passport", "quests:causes"):
        response = client.get(reverse(name))
        assert response.status_code == 200 and "no-store" in response["Cache-Control"]


def test_the_quests_page_leads_with_the_rhythm_and_the_passport_in_words(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("quests:index")).content.decode()
    assert "Your rhythm starts with one verified volunteer day in a month." in page
    assert "0 of 13 causes stamped" in page
    assert "streak" not in page.lower()


def test_the_causes_form_saves_and_says_so(client, volunteer):
    client.force_login(volunteer)
    response = client.post(reverse("quests:causes"), {"causes": ["food", "arts"]}, follow=True)
    assert response.redirect_chain[-1][0] == reverse("quests:index")
    assert "Your causes are saved." in response.content.decode()
    assert services.followed(volunteer) == ("arts", "food")


def test_the_causes_form_rejects_an_unknown_cause_and_saves_nothing(client, volunteer):
    client.force_login(volunteer)
    response = client.post(reverse("quests:causes"), {"causes": ["not-a-cause"]})
    assert response.status_code == 200 and services.followed(volunteer) == ()


def test_the_causes_page_ticks_what_the_member_follows(client, volunteer):
    services.save_causes(volunteer, ["animals"])
    client.force_login(volunteer)
    page = client.get(reverse("quests:causes")).content.decode()
    assert page.count("checked") == 1


def test_the_passport_page_shows_stamps_and_what_is_not_stamped(client, volunteer, org):
    hour(volunteer, org, ago(2), event=day_of(org, "food"))
    services.save_causes(volunteer, ["arts"])
    client.force_login(volunteer)
    page = client.get(reverse("quests:passport")).content.decode()
    assert "1 of 13 causes stamped" in page and "1 verified day" in page
    assert "Not stamped yet" in page and "You follow this cause" in page
    assert "4 more causes make you an Explorer" in page


def test_the_member_home_shows_the_quests_card_and_the_switch_removes_it(
    client, volunteer, set_quests
):
    client.force_login(volunteer)
    page = client.get(reverse("home:index")).content.decode()
    assert "Your quests" in page and "First steps: 1 of 5 done." in page
    assert reverse("quests:index") in page
    set_quests(enabled=False)
    assert "Your quests" not in client.get(reverse("home:index")).content.decode()


def test_the_account_menu_links_to_quests(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("home:index")).content.decode()
    assert page.count(f'href="{reverse("quests:index")}"') >= 2  # the menu and the home card


def test_the_home_card_costs_two_queries(volunteer, django_assert_num_queries):
    with django_assert_num_queries(2):
        card = services.home_card(volunteer, TODAY)
    assert card.steps_done == 1


def test_the_data_export_lists_the_followed_causes(volunteer):
    services.save_causes(volunteer, ["food"])
    rows = accounts.export_data(volunteer)["followed_causes"]
    assert [row["cause"] for row in rows] == ["food"]


def test_deleting_the_account_deletes_the_followed_causes(volunteer):
    services.save_causes(volunteer, ["food", "arts"])
    volunteer.delete()
    assert MemberCause.objects.count() == 0
