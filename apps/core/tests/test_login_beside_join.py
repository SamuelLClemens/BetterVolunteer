"""Log in beside the entry button: wherever a visitor is asked to join (Request an invitation while sign-up is by invitation) or register, the same row of buttons (and the top bar, on phones too) offers Log in (to the page they were on); a signed-in member sees neither."""

import re

import pytest
from django.utils import translation
from django.utils.http import urlencode

from apps.orgs.tests.conftest import make_user
from apps.profiles import services

LANGS = ("en", "he")


@pytest.fixture(autouse=True)
def english():
    """A page request leaves its language active; the tests that run next must start from English."""
    translation.activate("en")
    yield
    translation.deactivate()


def rows(html):
    """The inner HTML of every row of buttons (`<div class="actions">`) on a page."""
    return re.findall(r'<div class="actions">(.*?)</div>', html, re.S)


def back_to(path):
    return "?" + urlencode({"next": path})


@pytest.fixture
def vera(db, django_user_model):
    return make_user(django_user_model, "vera")


def pages(code, user):
    """(path, the entry button's address, the Log in address) for each page with a visitor's entry button."""
    services.set_visibility(user, "public")
    profile = f"/{code}/u/{services.profile_for(user).handle}/"
    levels, plans = f"/{code}/levels/", f"/{code}/plans/"
    ask, login = f"/{code}/waitlist/", f"/{code}/login/"
    return [
        (f"/{code}/", f"{ask}?as=member", login),
        (levels, f"{ask}?as=member", login + back_to(levels)),
        (profile, f"{ask}?as=member", login + back_to(profile)),
        (
            plans,
            f"/{code}/businesses/#partner",
            f"{login}?next={plans}",
        ),  # L6a: the founding-partner offer; its note keeps the slashes of the address
        (f"/{code}/nonprofits/", f"{ask}?as=nonprofit", login),
        (f"/{code}/businesses/", "#partner", login),  # L6a: the founding-partner form, same page
    ]


@pytest.mark.parametrize("code", LANGS)
def test_a_visitor_gets_log_in_in_the_row_after_the_entry_button(client, vera, code):
    for path, entry, login in pages(code, vera):
        response = client.get(path)
        assert response.status_code == 200, path
        found = [row for row in rows(response.content.decode()) if f'href="{entry}"' in row]
        assert found, (path, entry)
        for row in (
            found
        ):  # a page may repeat its entry button (a closing band); each row keeps Log in after it
            assert f'<a class="btn btn-primary" href="{entry}"' in row, path
            assert f'href="{login}"' in row, (path, login)
            assert row.index(f'href="{entry}"') < row.index(f'href="{login}"'), path


@pytest.mark.parametrize("code", LANGS)
def test_the_levels_profile_and_plans_buttons_are_secondary_outline_links(client, vera, code):
    for path, entry, login in pages(code, vera)[1:4]:
        row = next(r for r in rows(client.get(path).content.decode()) if f'href="{entry}"' in r)
        assert f'<a class="btn btn-outline" href="{login}">' in row, path


def top_bar(html):
    """The inner HTML of the top bar."""
    return re.search(r'<header class="topbar">(.*?)</header>', html, re.S).group(1)


@pytest.mark.parametrize("code", LANGS)
def test_the_top_bar_offers_log_in_just_before_join_to_a_visitor(client, code):
    for path in (f"/{code}/", f"/{code}/levels/", f"/{code}/nonprofits/"):
        bar = top_bar(client.get(path).content.decode())
        login = f'<a class="btn btn-outline topbar-login" href="/{code}/login/{back_to(path)}">'
        join = f'<a class="btn btn-primary" href="/{code}/waitlist/">'  # Request an invitation
        assert login in bar and join in bar, path
        assert bar.index(login) < bar.index(join), path


def test_a_signed_in_member_sees_no_log_in_in_the_top_bar(client, vera):
    client.force_login(vera)
    bar = top_bar(client.get("/en/levels/").content.decode())
    assert "topbar-login" not in bar and "/en/login/" not in bar


def test_a_signed_in_member_is_offered_neither_join_nor_log_in(client, vera):
    shown_to_members = pages("en", vera)[1:4]  # the home page sends a member to their start page
    client.force_login(vera)
    for path, entry, login in shown_to_members:
        html = client.get(path).content.decode()
        assert f'href="{entry}"' not in html and f'href="{login}"' not in html, path
        assert not any("/en/login/" in row or "/en/join/" in row for row in rows(html)), path
