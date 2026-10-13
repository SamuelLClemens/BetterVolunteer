"""Settings tests: sign-in required, name saving, data export and account deletion belong to the signed-in person only."""

import json

import pytest

from apps.accounts import services
from apps.accounts.models import User

SETTINGS = "/en/settings/"


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/en/settings/", "/en/settings/export/", "/en/settings/delete/"])
def test_anonymous_visitors_are_sent_to_log_in(client, path):
    response = client.get(path)
    assert response["Location"] == f"/en/login/?next={path}"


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
    assert client.get(SETTINGS).status_code == 302


@pytest.mark.django_db
def test_delete_cannot_be_triggered_by_a_get(client, member):
    client.force_login(member)
    client.get("/en/settings/delete/")
    assert User.objects.filter(pk=member.pk).exists()
