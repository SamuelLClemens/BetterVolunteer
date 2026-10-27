"""Registration tests: people without an account join first, a registered organization waits for approval, and the limits hold."""

import pytest

from apps.orgs import services
from apps.orgs.models import Membership, Organization

from .conftest import DETAILS, url

PAYLOAD = {key: value for key, value in DETAILS.items()}


def test_visitors_are_sent_to_join_and_come_back(client):
    response = client.get(url("new") + "?kind=business")
    assert response.status_code == 302
    assert response["Location"].startswith("/en/join/?")
    assert "as=business" in response["Location"]
    assert "next=%2Fen%2Fo%2Fnew%2F%3Fkind%3Dbusiness" in response["Location"]


def test_the_form_preselects_the_kind_from_the_door(client, stranger):
    client.force_login(stranger)
    html = client.get(url("new") + "?kind=business").content.decode()
    assert '<option value="business" selected>' in html


def test_registering_creates_a_pending_organization_owned_by_the_person(client, stranger):
    client.force_login(stranger)
    response = client.post(url("new"), PAYLOAD)
    org = Organization.objects.get()
    assert response.status_code == 302
    assert response["Location"] == url(
        "proof", org
    )  # no register number: the document step comes first (G1c)
    assert org.status == "pending" and org.slug == "city-shelter"
    assert Membership.objects.get(org=org, user=stranger).role == "owner"


def test_mistakes_show_inline_and_nothing_is_saved(client, stranger):
    client.force_login(stranger)
    response = client.post(url("new"), {**PAYLOAD, "name": "", "website": "javascript:alert(1)"})
    html = response.content.decode()
    assert response.status_code == 200
    assert html.count('class="errorlist"') == 2
    assert not Organization.objects.exists()


def test_a_person_may_own_only_a_few_organizations(client, stranger):
    client.force_login(stranger)
    for count in range(services.MAX_OWNED):
        assert client.post(url("new"), {**PAYLOAD, "name": f"Group {count}"}).status_code == 302
    response = client.post(url("new"), {**PAYLOAD, "name": "One too many"})
    assert response.status_code == 200
    assert "You already run 5 organizations" in response.content.decode()
    assert Organization.objects.count() == services.MAX_OWNED


@pytest.mark.parametrize(
    ("names", "slugs"),
    [
        (["City Shelter", "City Shelter"], ["city-shelter", "city-shelter-2"]),
        (["עדיף להתנדב"], ["nonprofit"]),  # a name with no Latin letters falls back to the kind
        (["New"], ["new-org"]),  # "new" is the registration path, not a slug
    ],
)
def test_slugs_are_english_unique_and_never_a_path_word(stranger, names, slugs):
    made = [services.register(stranger, {**DETAILS, "name": name}).slug for name in names]
    assert made == slugs
