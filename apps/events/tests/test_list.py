"""Opportunities page tests: open without an account, honest empty state, shared steps and right-to-left layout."""

import pytest

pytestmark = pytest.mark.django_db


def test_opportunities_open_without_an_account(client):
    response = client.get("/en/opportunities/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "Volunteer opportunities near you" in html
    assert "No volunteer opportunities are listed yet" in html
    assert 'href="/en/nonprofits/"' in html
    assert "How it works" in html


def test_explore_is_marked_as_the_current_section(client):
    html = client.get("/en/opportunities/").content.decode()
    assert 'href="/en/opportunities/" aria-current="page"' in html


@pytest.mark.parametrize("code", ["he", "ar"])
def test_opportunities_lay_out_right_to_left(client, code):
    html = client.get(f"/{code}/opportunities/").content.decode()
    assert f'<html lang="{code}" dir="rtl">' in html


def test_only_safe_methods_are_allowed(client):
    assert client.post("/en/opportunities/").status_code == 405
