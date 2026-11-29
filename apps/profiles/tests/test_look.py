"""Laying out a profile (PV1c): blocks move one place at a time and keep any block added later, only a part others can see can be hidden, every choice is checked against what is on offer, the editor works as plain forms in English and Hebrew, and Download my data carries the choices."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts import services as accounts
from apps.mascot import kit
from apps.profiles import look, services


@pytest.fixture
def vera_client(volunteer):
    client = Client()
    client.force_login(volunteer)
    return client


def keys(user):
    return [block.key for block in look.ordered(services.profile_for(user))]


def test_a_new_page_draws_the_blocks_in_their_own_places(volunteer):
    assert keys(volunteer) == look.default_order()
    assert keys(volunteer)[:2] == ["stats", "badges"]


def test_a_block_moves_one_place_and_stops_at_either_end(volunteer):
    look.move(volunteer, "endorsements", -1)
    order = keys(volunteer)
    assert order.index("endorsements") == order.index("skills") - 1
    look.move(volunteer, order[0], -1)
    assert keys(volunteer) == order  # the first block cannot go higher
    with pytest.raises(ValueError):
        look.move(volunteer, "no-such-block", 1)


def test_a_block_registered_later_joins_in_its_own_place(volunteer, monkeypatch):
    look.move(volunteer, "endorsements", -1)
    monkeypatch.setitem(look._blocks, "later", look.Block("later", "Later", "x.html", "stats", 15))
    order = keys(volunteer)
    assert "later" in order and order.index("endorsements") < order.index("skills")
    monkeypatch.delitem(look._blocks, "later")
    assert "later" not in keys(volunteer)  # a block no longer registered is skipped, never an error


def test_only_a_part_others_could_see_can_be_hidden(volunteer):
    with pytest.raises(ValueError):
        look.set_hidden(volunteer, "impact", True)  # only the owner ever sees it
    look.set_hidden(volunteer, "skills", True)
    look.set_hidden(volunteer, "skills", True)
    assert services.profile_for(volunteer).hidden_blocks == ["skills"]
    look.set_hidden(volunteer, "skills", False)
    assert services.profile_for(volunteer).hidden_blocks == []


def test_every_choice_is_checked_against_what_is_on_offer(volunteer):
    for bad in (
        lambda: look.set_accent(volunteer, "#ff0000"),
        lambda: look.set_avatar(volunteer, "hero-wave.svg"),  # a file name is never a pose
        lambda: look.set_pin(
            volunteer, "badge", "regular", services.build(services.profile_for(volunteer))
        ),
        lambda: look.set_pin(
            volunteer, "memory", "1", services.build(services.profile_for(volunteer))
        ),
    ):
        with pytest.raises(ValueError):
            bad()
    look.set_accent(volunteer, "teal")
    look.set_accent(volunteer, "")  # back to the site's colour
    assert services.profile_for(volunteer).accent == ""


def test_the_editor_saves_each_choice_and_returns_to_its_part(vera_client, volunteer):
    save = reverse("profiles:look_save")
    response = vera_client.post(save, {"do": "accent", "accent": "gold"})
    assert response.status_code == 302 and response["Location"].endswith("#accent")
    response = vera_client.post(save, {"do": "down", "key": "stats"})
    assert response["Location"].endswith("#block-stats")
    response = vera_client.post(save, {"do": "hide", "key": "endorsements"})
    profile = services.profile_for(volunteer)
    assert profile.accent == "gold" and keys(volunteer)[1] == "stats"
    assert profile.hidden_blocks == ["endorsements"]
    if kit.keys():
        vera_client.post(save, {"do": "avatar", "pose": kit.keys()[0]})
        assert services.profile_for(volunteer).avatar_pose == kit.keys()[0]


def test_a_choice_not_on_offer_changes_nothing_and_says_so(vera_client, volunteer):
    save = reverse("profiles:look_save")
    for data in (
        {"do": "accent", "accent": "red"},
        {"do": "hide", "key": "impact"},
        {"do": "drop"},
    ):
        response = vera_client.post(save, data, follow=True)
        assert "That choice is not on offer. Nothing was changed." in response.content.decode()
    profile = services.profile_for(volunteer)
    assert (profile.accent, profile.hidden_blocks) == ("", [])


def test_the_editor_is_for_its_member_only_and_needs_a_form_token(volunteer, client):
    assert client.get(reverse("profiles:look")).status_code == 302  # to sign in
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(volunteer)
    assert (
        strict.post(reverse("profiles:look_save"), {"do": "accent", "accent": "gold"}).status_code
        == 403
    )
    assert services.profile_for(volunteer).accent == ""


@pytest.mark.parametrize("language", ["en", "he"])
def test_the_editor_draws_without_a_script_in_both_languages(vera_client, language, he_live):
    vera_client.cookies["django_language"] = language
    response = vera_client.get(reverse("profiles:look").replace("/en/", f"/{language}/"))
    html = response.content.decode()
    assert response.status_code == 200 and response["X-Robots-Tag"] == "noindex, nofollow"
    assert "<script" not in html.split("<main", 1)[1].split("</main>", 1)[0]
    assert html.count('name="do"') >= len(look.default_order())
    assert 'id="accent"' in html and 'id="order"' in html and 'id="pin"' in html
    if language == "he":
        assert 'dir="rtl"' in html


def test_download_my_data_carries_the_layout(volunteer):
    look.set_accent(volunteer, "leaf")
    look.set_hidden(volunteer, "skills", True)
    mine = look.export(volunteer)
    assert (
        mine["accent"] == "leaf" and mine["hidden_blocks"] == ["skills"] and mine["pinned"] is None
    )
    assert accounts.export_data(volunteer)["profile_look"] == mine
