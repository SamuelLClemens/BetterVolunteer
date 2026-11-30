"""Join tests: a stranger joins in English and Hebrew, a repeated address changes nothing, and what the page and the answers show is the same for a new, a listed, an account's and a script's address."""

import pytest
from django.core import mail

from apps.waitlist import config
from apps.waitlist.models import Entry

from .conftest import FORM, JOIN, confirm_path, sign_up


@pytest.mark.django_db
def test_an_anonymous_visitor_sees_the_form_without_scripts_or_inline_styles(client):
    html = client.get(JOIN).content.decode()
    for name in (
        "email",
        "door",
        "country",
        "language",
        "city",
        "org_name",
        "org_number",
        "consent",
        "wl_extra",
    ):
        assert f'name="{name}"' in html, name
    assert "<script" not in html.replace("<script src=", "") and 'style="' not in html
    assert "No IP address is stored" in html


@pytest.mark.django_db
def test_the_form_is_a_right_to_left_page_in_hebrew(client):
    html = client.get("/he/waitlist/").content.decode()
    assert (
        'dir="rtl"' in html and 'name="consent"' in html and '<option value="IL" selected' in html
    )


@pytest.mark.django_db
@pytest.mark.parametrize("door", ["member", "nonprofit", "business"])
def test_the_door_comes_from_the_link(client, door):
    html = client.get(f"{JOIN}?as={door}").content.decode()
    assert f'<option value="{door}" selected' in html


@pytest.mark.django_db
def test_a_stranger_joins_and_gets_one_confirmation_email(client):
    response = sign_up(
        client, "Ada@Example.com ", org_name="  Haifa   Helpers ", org_number="580-1"
    )
    assert response.status_code == 302 and response["Location"] == "/en/waitlist/thanks/"
    entry = Entry.objects.get()
    assert (entry.email, entry.door, entry.country, entry.language, entry.city) == (
        "ada@example.com",
        "member",
        "IL",
        "en",
        "Haifa",
    )
    assert (entry.org_name, entry.org_number) == ("Haifa Helpers", "580-1")
    assert entry.consent_version == config.settings().consent_version and entry.consent_at
    assert entry.confirm_sent_at and not entry.confirmed_at
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["ada@example.com"]
    assert "waiting list" in mail.outbox[0].subject
    assert "/waitlist/remove/" in mail.outbox[0].body and confirm_path()


@pytest.mark.django_db
def test_no_address_of_the_visitor_is_kept_with_an_entry(client):
    client.post(JOIN, FORM, REMOTE_ADDR="203.0.113.9")
    names = {field.name for field in Entry._meta.fields}
    assert not any("ip" in name.split("_") or name == "remote_addr" for name in names)
    assert "203.0.113.9" not in repr(list(Entry.objects.values()))


@pytest.mark.django_db
def test_the_confirmation_email_follows_the_language_chosen(client):
    sign_up(client, language="he")
    assert confirm_path().startswith("/he/waitlist/confirm/")


@pytest.mark.django_db
def test_a_repeated_address_changes_nothing_and_sends_nothing(client):
    sign_up(client)
    before = list(Entry.objects.values())
    again = sign_up(client, door="business", country="US", city="Boston", language="he")
    assert again.status_code == 302 and again["Location"] == "/en/waitlist/thanks/"
    assert list(Entry.objects.values()) == before
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_every_kind_of_address_gets_the_identical_answer(client, django_user_model):
    django_user_model.objects.create_user("has-account@example.com")
    answers = {}
    for label, email, extra in (
        ("new", "new@example.com", {}),
        ("listed", "new@example.com", {}),
        ("account", "has-account@example.com", {}),
        ("script", "script@example.com", {"wl_extra": "http://spam.example"}),
    ):
        response = sign_up(client, email, **extra)
        page = client.get(response["Location"])
        answers[label] = (
            response.status_code,
            response["Location"],
            page.status_code,
            page.content,
        )
    assert len(set(answers.values())) == 1, answers
    assert not Entry.objects.filter(email="script@example.com").exists()


@pytest.mark.django_db
def test_an_address_that_already_has_an_account_is_marked_joined(client, django_user_model):
    user = django_user_model.objects.create_user("has-account@example.com")
    sign_up(client, "has-account@example.com")
    entry = Entry.objects.get()
    assert entry.user == user and entry.joined_at


@pytest.mark.django_db
@pytest.mark.parametrize(
    "over",
    [
        {"consent": ""},
        {"email": "not-an-email"},
        {"door": "admin"},
        {"country": ""},
        {"language": "klingon"},
        {"city": "x" * 81},
    ],
)
def test_a_bad_form_shows_its_errors_and_keeps_nothing(client, over):
    response = client.post(JOIN, {**FORM, **over})
    assert response.status_code == 200 and b"errorlist" in response.content
    assert not Entry.objects.exists() and mail.outbox == []


@pytest.mark.django_db
def test_a_tripped_honeypot_keeps_nothing_and_sends_nothing(client):
    response = client.post(JOIN, {**FORM, "wl_extra": "x"})
    assert response.status_code == 302 and not Entry.objects.exists() and mail.outbox == []
