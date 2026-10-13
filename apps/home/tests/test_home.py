"""Member home tests: a login is needed, the page greets by name and offers one action, and it lays out right to left."""

import pytest


@pytest.mark.django_db
def test_visitors_are_sent_to_log_in(client):
    assert client.get("/en/home/")["Location"] == "/en/login/?next=/en/home/"


@pytest.mark.django_db
def test_members_see_a_greeting_one_action_and_the_cards(client, django_user_model):
    client.force_login(
        django_user_model.objects.create_user("grace@example.com", display_name="Grace")
    )
    html = client.get("/en/home/").content.decode()
    assert "Welcome, Grace" in html
    assert html.count('class="btn btn-primary"') == 1
    assert 'href="/en/opportunities/"' in html
    for card in ("Now", "Next", "Hours and level"):
        assert f"<h3>{card}</h3>" in html


@pytest.mark.django_db
def test_home_is_marked_current_in_the_member_navigation(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("grace@example.com"))
    assert 'href="/en/home/" aria-current="page"' in client.get("/en/home/").content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["he", "ar"])
def test_home_lays_out_right_to_left(client, django_user_model, code):
    client.force_login(django_user_model.objects.create_user("grace@example.com"))
    assert f'<html lang="{code}" dir="rtl">' in client.get(f"/{code}/home/").content.decode()


@pytest.mark.django_db
def test_only_safe_methods_are_allowed(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("grace@example.com"))
    assert client.post("/en/home/").status_code == 405
