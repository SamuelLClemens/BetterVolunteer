"""Settings tests: sign-in required, name saving, data export, and account deletion (only for the signed-in person, after a recent sign-in)."""

import json
import time

import pytest

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.signals import SESSION_KEY

SETTINGS = "/en/settings/"


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/en/settings/export/", "/en/settings/delete/"])
def test_anonymous_visitors_are_sent_to_log_in(client, path):
    response = client.get(path)
    assert response["Location"] == f"/en/login/?next={path}"


@pytest.mark.django_db
def test_a_visitor_gets_a_short_settings_page_with_a_way_to_log_in(client):
    response = client.get(SETTINGS)
    html = response.content.decode()
    assert response.status_code == 200 and 'href="/en/login/"' in html
    assert 'id="account-title"' not in html and "Delete my account" not in html
    assert client.post(SETTINGS, {"first_name": "x"})["Location"].startswith("/en/login/")


@pytest.mark.django_db
def test_settings_page_shows_name_passkeys_and_data_choices(client, member):
    client.force_login(member)
    html = client.get(SETTINGS).content.decode()
    assert "grace@example.com" in html
    assert 'name="display_name"' in html
    assert 'href="/en/accounts/2fa/webauthn/"' in html
    assert "Add a passkey" in html
    assert 'href="/en/settings/export/"' in html
    assert 'href="/en/settings/delete/"' in html


@pytest.mark.django_db
def test_the_name_can_be_changed(client, member):
    client.force_login(member)
    response = client.post(SETTINGS, {"display_name": "Grace H."})
    assert response["Location"] == SETTINGS
    member.refresh_from_db()
    assert member.display_name == "Grace H."


@pytest.mark.django_db
def test_export_holds_only_the_signed_in_persons_data(client, member):
    User.objects.create_user("someone-else@example.com")
    client.force_login(member)
    response = client.get("/en/settings/export/")
    assert "attachment" in response["Content-Disposition"]
    data = json.loads(response.content)
    assert data["account"]["email"] == "grace@example.com"
    assert "someone-else@example.com" not in response.content.decode()
    assert data["passkeys"] == []


@pytest.mark.django_db
def test_other_apps_can_add_their_data_to_the_export(member):
    @services.exporter("test_hours")
    def hours(user):
        return [{"hours": 2}]

    try:
        assert services.export_data(member)["test_hours"] == [{"hours": 2}]
    finally:
        services._exporters.pop("test_hours")


@pytest.mark.django_db
def test_a_wrong_email_does_not_delete_the_account(client, member):
    client.force_login(member)
    response = client.post("/en/settings/delete/", {"email": "someone-else@example.com"})
    assert response.status_code == 200
    assert "not the email address of this account" in response.content.decode()
    assert User.objects.filter(pk=member.pk).exists()


@pytest.mark.django_db
def test_deleting_removes_the_account_and_signs_out(client, member):
    client.force_login(member)
    response = client.post("/en/settings/delete/", {"email": "GRACE@example.com"})
    assert response["Location"] == "/en/"
    assert not User.objects.filter(pk=member.pk).exists()
    assert b'id="account-title"' not in client.get(SETTINGS).content  # a visitor's page now


@pytest.mark.django_db
def test_delete_cannot_be_triggered_by_a_get(client, member):
    client.force_login(member)
    client.get("/en/settings/delete/")
    assert User.objects.filter(pk=member.pk).exists()


def sign_in_long_ago(client, member, seconds=3600):
    client.force_login(member)
    session = client.session
    session[SESSION_KEY] = time.time() - seconds
    session.save()


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_an_old_sign_in_must_log_in_again_before_deleting(client, member, method):
    sign_in_long_ago(client, member)
    data = {"email": member.email} if method == "post" else {}
    response = getattr(client, method)("/en/settings/delete/", data)
    assert response["Location"] == "/en/login/?next=%2Fen%2Fsettings%2Fdelete%2F"
    assert User.objects.filter(pk=member.pk).exists()
    assert b'id="account-title"' not in client.get(SETTINGS).content  # the old session was ended


@pytest.mark.django_db
def test_a_session_with_no_sign_in_record_counts_as_old(client, member):
    client.force_login(member)
    session = client.session
    del session[SESSION_KEY]
    session.save()
    assert client.get("/en/settings/delete/")["Location"].startswith("/en/login/")


@pytest.mark.django_db
def test_logging_in_again_brings_the_person_back_to_the_delete_page(client, member, code_sent):
    sign_in_long_ago(client, member)
    login = client.get("/en/settings/delete/")["Location"]
    notice = client.get(login).content.decode()
    assert "please log in again before deleting it" in notice
    response = client.post(
        login.split("?")[0], {"email": member.email, "next": "/en/settings/delete/"}
    )
    response = client.post(response["Location"], {"code": code_sent()})
    assert response["Location"] == "/en/settings/delete/"
    assert client.get("/en/settings/delete/").status_code == 200
    response = client.post("/en/settings/delete/", {"email": member.email})
    assert response["Location"] == "/en/"
    assert not User.objects.filter(pk=member.pk).exists()


@pytest.mark.django_db
def test_the_export_and_settings_do_not_need_a_recent_sign_in(client, member):
    sign_in_long_ago(client, member)
    assert client.get(SETTINGS).status_code == 200
    assert client.get("/en/settings/export/").status_code == 200


@pytest.mark.django_db
def test_settings_groups_its_choices_as_list_rows(client, member):
    """BV-UI8: the name form is the only card; passkeys, authenticator, privacy, notices and data are 56 px list rows."""
    client.force_login(member)
    html = client.get(SETTINGS).content.decode()
    assert html.count('class="row-list settings-rows"') == 3
    assert 'href="/en/accounts/2fa/authenticator/"' in html or "Set up an authenticator app" in html
    assert 'class="row-item row-danger" href="/en/settings/delete/"' in html
