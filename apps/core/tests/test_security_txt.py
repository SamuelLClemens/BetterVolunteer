"""security.txt (BVA-01): /.well-known/security.txt answers 200 text/plain outside the language prefixes with the role address and an Expires date that is still in the future and under a year ahead."""

from datetime import UTC, datetime, timedelta

from apps.core import securitytxt


def fields(text):
    return dict(line.split(": ", 1) for line in text.splitlines() if line)


def test_served_as_plain_text(client):
    response = client.get("/.well-known/security.txt")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    data = fields(response.content.decode())
    assert data["Contact"] == "mailto:security@bettervolunteer.org"
    assert data["Canonical"].endswith("/.well-known/security.txt")


def test_expires_is_in_the_future_and_within_a_year():
    expires = datetime.strptime(securitytxt.EXPIRES, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    now = datetime.now(UTC)
    assert expires > now, "security.txt has expired: renew EXPIRES in apps/core/securitytxt.py"
    assert expires < now + timedelta(days=366)


def test_only_safe_methods(client):
    assert client.post("/.well-known/security.txt").status_code == 405
