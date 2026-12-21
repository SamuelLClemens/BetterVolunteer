"""BV-MENU-FIX: with the database not answering (the US database refused connections from 2026-12-16), the bottom menu led to bare 500 pages: every tab that reads data looked dead. A page that needs the database now answers 503 inside the site shell with its menu, the Businesses page shows its offer without the numbers, and pages that need nothing stay 200."""

import pytest
from django.db import OperationalError
from django.db.backends.base.base import BaseDatabaseWrapper
from django.test import Client

NEEDS_DATABASE = ["/en/find/", "/en/calendar/", "/en/opportunities/", "/en/jobs/"]
NEEDS_NOTHING = ["/en/nonprofits/", "/en/businesses/", "/en/levels/", "/en/plans/", "/en/login/"]


@pytest.fixture
def database_down(monkeypatch):
    """Every attempt to use the database fails, as with a refused connection. Pages are fetched with the failure switched on only after the test database exists."""

    def refuse(self):
        raise OperationalError("connection refused (synthetic)")

    monkeypatch.setattr(BaseDatabaseWrapper, "ensure_connection", refuse)


@pytest.mark.django_db
@pytest.mark.parametrize("path", NEEDS_DATABASE)
def test_a_page_that_needs_the_database_answers_503_inside_the_shell(path, database_down):
    response = Client(raise_request_exception=False).get(path)
    html = response.content.decode()
    assert response.status_code == 503, path
    assert response["Retry-After"] == "120" and "no-store" in response["Cache-Control"]
    assert "This page is paused for a moment" in html
    assert (
        '<nav class="bottombar"' in html and 'href="/en/nonprofits/"' in html
    )  # the menu still works


@pytest.mark.django_db
@pytest.mark.parametrize("path", NEEDS_NOTHING)
def test_a_page_that_needs_nothing_stays_up(path, database_down):
    assert Client(raise_request_exception=False).get(path).status_code == 200, path


@pytest.mark.django_db
def test_every_bottom_menu_tab_answers_for_a_visitor_when_the_database_is_up():
    client = Client()
    bar = client.get("/en/").context["nav_bar"]
    assert len(bar) >= 2
    for entry in bar:
        assert client.get(entry["url"]).status_code in (200, 302), entry["url"]
