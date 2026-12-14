"""Join tests: the door is saved, invitation-only holds, 18+ is required, and sign-up ends logged in."""

import pytest
from django.core import mail

from apps.accounts.models import User
from apps.accounts.tests.conftest import BORN

JOIN = "/en/join/"


def join(client, email="ada@example.com", door="member", age=True, **extra):
    data = {"email": email, "door": door, **BORN, **extra}
    if age:
        data["confirm_age"] = "on"
    return client.post(JOIN, data)


@pytest.mark.django_db
def test_join_page_asks_for_email_and_age_and_says_it_is_by_invitation(client):
    html = client.get(JOIN).content.decode()
    assert 'name="email"' in html
    assert 'name="confirm_age"' in html
    assert "open by invitation" in html and "during the pilot" not in html
    assert 'name="door" value="member"' in html


@pytest.mark.django_db
@pytest.mark.parametrize("door", ["member", "nonprofit", "business"])
def test_join_keeps_the_door_in_the_form(client, door):
    html = client.get(f"{JOIN}?as={door}").content.decode()
    assert f'name="door" value="{door}"' in html


@pytest.mark.django_db
def test_an_unknown_door_becomes_member(client):
    assert 'name="door" value="member"' in client.get(f"{JOIN}?as=admin").content.decode()


@pytest.mark.django_db
def test_an_uninvited_email_is_turned_away(client):
    response = join(client, "stranger@example.com")
    assert response.status_code == 200
    assert "open by invitation" in response.content.decode()
    assert not User.objects.filter(email="stranger@example.com").exists()
    assert mail.outbox == []


@pytest.mark.django_db
def test_without_the_18_plus_box_nobody_joins(client, invited):
    response = join(client, invited, age=False)
    assert response.status_code == 200
    assert "aged 18 and over" in response.content.decode()
    assert not User.objects.filter(email=invited).exists()


@pytest.mark.django_db
def test_an_open_site_lets_anyone_join(client, settings):
    settings.INVITE_ONLY = False
    assert join(client, "stranger@example.com").status_code == 302


@pytest.mark.django_db
def test_joining_by_email_code_signs_in_and_saves_the_door(client, invited, code_sent):
    response = join(client, invited, door="nonprofit")
    assert response["Location"].endswith("/accounts/confirm-email/")
    response = client.post(response["Location"], {"code": code_sent()})
    assert response.status_code == 302
    user = User.objects.get(email=invited)
    assert user.start == "nonprofit"
    assert user.adult_confirmed_at is not None
    assert not user.has_usable_password()
    assert client.get("/en/home/").status_code == 200  # signed in; organisations (C2) come later


@pytest.mark.django_db
def test_a_member_lands_on_the_member_home(client, invited, code_sent):
    response = client.post(join(client, invited)["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/home/first-day/"


@pytest.mark.django_db
def test_next_returns_to_the_page_that_asked(client, invited, code_sent):
    response = client.post(
        JOIN,
        {
            "email": invited,
            "door": "member",
            "confirm_age": "on",
            **BORN,
            "next": "/en/opportunities/",
        },
    )
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/opportunities/"


@pytest.mark.django_db
def test_a_wrong_code_does_not_sign_in(client, invited):
    response = client.post(join(client, invited)["Location"], {"code": "ZZZZ-ZZZZ"})
    assert response.status_code == 200
    assert client.get("/en/home/").status_code == 302


@pytest.mark.django_db
def test_joining_with_an_existing_address_creates_no_second_account(client, member):
    join(client, member.email)
    assert User.objects.filter(email=member.email).count() == 1


@pytest.mark.django_db
def test_signed_in_people_are_sent_on_from_join(client, member):
    client.force_login(member)
    assert client.get(JOIN)["Location"] == "/en/home/"


@pytest.mark.django_db
def test_join_page_wraps_its_parts_so_the_phone_shows_the_form_first(client):
    """BV-UI6: the .join wrapper holds the form, the invitation note and the passkey door; birthdate.css orders them."""
    html = client.get(JOIN).content.decode()
    assert '<div class="join">' in html and 'class="join-invite"' in html
    assert (
        html.index('<div class="join">')
        < html.index('<form class="form"')
        < html.index("Already have an account?")
    )


def test_join_says_what_happens_next_right_under_the_button(client):
    """BV-J2: one plain line after "Email me a code" says a link and a code are emailed and no password is made."""
    html = client.get(JOIN).content.decode()
    assert (
        html.index("Email me a code") < html.index('class="help join-next"') < html.index("</form>")
    )
    assert "no password to remember" in html
