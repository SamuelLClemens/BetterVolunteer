"""Log in beside Join: wherever a visitor is asked to join or register, the same row of buttons offers Log in (to the page they were on); a signed-in member sees neither."""

import re

import pytest
from django.utils.http import urlencode

from apps.orgs.tests.conftest import make_user
from apps.profiles import services

LANGS = ("en", "he")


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
    join, login = f"/{code}/join/", f"/{code}/login/"
    return [
        (f"/{code}/", join, login),
        (levels, join + back_to(levels), login + back_to(levels)),
        (profile, join + back_to(profile), login + back_to(profile)),
        (plans, join + "?as=business", f"{login}?next={plans}"),  # the plans note keeps its slashes
        (f"/{code}/nonprofits/", f"/{code}/o/new/?kind=nonprofit", login),
        (f"/{code}/businesses/", f"/{code}/o/new/?kind=business", login),
    ]


@pytest.mark.parametrize("code", LANGS)
def test_a_visitor_gets_log_in_in_the_row_after_the_entry_button(client, vera, code):
    for path, entry, login in pages(code, vera):
        response = client.get(path)
        assert response.status_code == 200, path
        found = [row for row in rows(response.content.decode()) if f'href="{entry}"' in row]
        assert len(found) == 1, (path, entry)
        row = found[0]
        assert f'<a class="btn btn-primary" href="{entry}"' in row, path
        assert f'href="{login}"' in row, (path, login)
        assert row.index(f'href="{entry}"') < row.index(f'href="{login}"'), path


@pytest.mark.parametrize("code", LANGS)
def test_the_levels_profile_and_plans_buttons_are_secondary_outline_links(client, vera, code):
    for path, entry, login in pages(code, vera)[1:4]:
        row = next(r for r in rows(client.get(path).content.decode()) if f'href="{entry}"' in r)
        assert f'<a class="btn btn-outline" href="{login}">' in row, path


def test_a_signed_in_member_is_offered_neither_join_nor_log_in(client, vera):
    shown_to_members = pages("en", vera)[1:4]  # the home page sends a member to their start page
    client.force_login(vera)
    for path, entry, login in shown_to_members:
        html = client.get(path).content.decode()
        assert f'href="{entry}"' not in html and f'href="{login}"' not in html, path
        assert not any("/en/login/" in row or "/en/join/" in row for row in rows(html)), path
