"""The link-preview card (C10b): off until its switch; a public profile's card is a 1200 x 630 PNG that a visitor, another member and the owner all get byte for byte, made only from the level and verified hours a visitor may see and holding no name, photo or file data; a profile no visitor may open, an unknown handle and a switched-off card are the same 404; the page's preview tags point at the card; an unchanged card answers 304 and a profile made private stops answering at once."""

import io
import re

import pytest
from django.test import Client
from PIL import Image

from apps.audience.models import CONNECTIONS, ONLY_ME
from apps.levels import services as levels
from apps.profiles import card, sections, services, shareconfig

from .conftest import share

PNG = b"\x89PNG\r\n\x1a\n"


def handle_of(user):
    return services.profile_for(user).handle


def card_url(user):
    return f"/en/u/{handle_of(user)}/card.png"


def page_url(user):
    return f"/en/u/{handle_of(user)}/"


def meta(html, key):
    found = re.search(rf'<meta (?:property|name)="{re.escape(key)}" content="([^"]*)"', html)
    return found[1] if found else None


def made_public(user):
    services.set_visibility(user, "public")
    return user


@pytest.fixture
def on(share_switch):
    """The card switch on, as in the sandbox; the data file ships it off."""
    share_switch(card_enabled=True)


@pytest.fixture
def drawn(monkeypatch):
    """What `card.render` was asked to draw, as (level number or None, hours or None) per call."""
    calls = []
    real = card.render

    def spy(standing=None, hours=None):
        calls.append((standing.level.number if standing else None, hours))
        return real(standing, hours)

    monkeypatch.setattr(card, "render", spy)
    return calls


def test_nothing_changes_while_the_switch_is_off(client, climber):
    made_public(climber)
    assert shareconfig.card_enabled() is False  # the file ships OFF (legal items 537 and 540)
    assert client.get(card_url(climber)).status_code == 404
    html = client.get(page_url(climber)).content.decode()
    assert meta(html, "twitter:card") == "summary" and meta(html, "og:image:width") == "200"
    client.force_login(climber)
    assert "share-picture" not in client.get("/en/profile/").content.decode()


def test_a_public_card_is_a_png_of_the_right_size_and_the_same_for_everyone(
    client, climber, walt, on
):
    made_public(climber)
    bodies = []
    for who in (None, walt, climber):
        if who:
            client.force_login(who)
        response = client.get(card_url(climber))
        assert response.status_code == 200 and response["Content-Type"] == "image/png"
        body = response.content
        assert body.startswith(PNG)
        image = Image.open(io.BytesIO(body))
        assert image.format == "PNG" and image.size == (1200, 630)
        bodies.append(body)
    assert bodies[0] == bodies[1] == bodies[2]
    assert response["Content-Disposition"] == "inline"  # no file name anywhere
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "no-cache" and response["ETag"].startswith('"')
    assert "sandbox" in response["Content-Security-Policy"]


def test_the_card_is_drawn_from_the_level_and_hours_alone_and_holds_no_file_data(
    client, climber, on, drawn
):
    made_public(climber)
    body = client.get(card_url(climber)).content
    assert drawn == [(4, 72)]  # Blueberry, 72 verified hours: no name, photo or handle is passed in
    image = Image.open(io.BytesIO(body))
    assert image.info == {} and not getattr(image, "text", {})
    assert b"Vera" not in body and handle_of(climber).encode() not in body


def test_the_card_shows_only_what_a_visitor_may_see(client, climber, on, drawn):
    made_public(climber)
    sections.set_section(climber, sections.STATS, ONLY_ME)
    client.get(card_url(climber))
    assert drawn[-1] == (4, None)  # the level only: the hours are hidden
    sections.set_section(climber, sections.LEVEL, ONLY_ME)
    body = client.get(card_url(climber)).content
    assert body == card.site_picture()  # neither: the site's own picture, nothing of the member
    html = client.get(page_url(climber)).content.decode()
    assert "card.png" not in html and meta(html, "og:image:width") == "200"


def test_the_pages_preview_tags_point_at_the_card_and_the_card_renders(client, climber, on):
    made_public(climber)
    html = client.get(page_url(climber)).content.decode()
    assert meta(html, "og:image") == f"http://testserver{card_url(climber)}"
    assert meta(html, "og:image:width") == "1200" and meta(html, "og:image:height") == "630"
    assert meta(html, "twitter:card") == "summary_large_image" and meta(html, "og:image:alt")
    response = client.get(meta(html, "og:image").removeprefix("http://testserver"))
    assert response.status_code == 200 and response["Content-Type"] == "image/png"
    assert response.content.startswith(PNG) and len(response.content) > 5_000


def test_a_profile_no_visitor_may_open_has_no_card_and_looks_like_an_unknown_handle(
    client, climber, on
):
    private = client.get(card_url(climber))  # the profile exists but is Only me
    unknown = client.get("/en/u/zzzzzzzzzz/card.png")
    assert private.status_code == unknown.status_code == 404
    assert private.content == unknown.content
    client.force_login(climber)
    assert (
        client.get(card_url(climber)).status_code == 404
    )  # even its owner: the card is what a visitor gets


def test_a_members_only_profile_gets_no_card_and_its_page_no_preview(world, on):
    profile = share(world, CONNECTIONS)
    address = f"/en/u/{profile.handle}/"
    assert Client().get(f"{address}card.png").status_code == 404
    member = Client()
    member.force_login(world.connection)
    assert member.get(f"{address}card.png").status_code == 404  # signed in changes nothing
    html = member.get(address).content.decode()
    assert "og:image" not in html and "card.png" not in html


def test_an_unchanged_card_answers_304_and_a_profile_made_private_stops_answering(
    client, climber, on
):
    made_public(climber)
    etag = client.get(card_url(climber))["ETag"]
    again = client.get(card_url(climber), headers={"If-None-Match": etag})
    assert again.status_code == 304 and again.content == b"" and again["ETag"] == etag
    services.set_visibility(climber, "private")
    gone = client.get(card_url(climber), headers={"If-None-Match": etag})
    assert gone.status_code == 404


def test_only_reading_is_allowed(client, climber, on):
    made_public(climber)
    assert client.post(card_url(climber)).status_code == 405
    assert client.head(card_url(climber)).status_code == 200


def test_the_owners_page_previews_the_card_only_while_a_visitor_may_open_it(client, climber, on):
    made_public(climber)
    client.force_login(climber)
    html = client.get("/en/profile/").content.decode()
    assert 'class="share-picture"' in html and card_url(climber) in html
    services.set_visibility(climber, "private")
    html = client.get("/en/profile/").content.decode()
    assert "share-picture" not in html and "card.png" not in html


def test_the_card_is_the_same_every_time_and_a_card_without_figures_is_the_sites_picture():
    standing = levels.standing_for(60 * 72)
    assert card.render(standing, 72) == card.render(standing, 72)
    assert card.render(None, None) == card.site_picture()
    assert Image.open(io.BytesIO(card.site_picture())).size == (1200, 630)


@pytest.mark.parametrize("minutes", [0, 60, 600, 60 * 72, 60 * 5000, 60 * 999_999])
@pytest.mark.parametrize("hidden", ["none", "level", "hours"])
def test_every_mix_of_figures_draws_a_card_of_the_right_size(minutes, hidden):
    standing = None if hidden == "level" else levels.standing_for(minutes)
    hours = None if hidden == "hours" else minutes // 60
    image = Image.open(io.BytesIO(card.render(standing, hours)))
    assert image.size == (1200, 630)
