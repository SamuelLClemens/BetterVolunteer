"""The staff review screen (L8a): who may open it, what it shows beside the register, and how a decision is recorded."""

import pytest
from django.urls import reverse

from apps.orgs import review, services
from apps.orgs.models import ClaimDocument, Membership, RegistryClaim

from .conftest import DETAILS

OFFICIAL = {"official_name": "Example Food Bank Inc", "official_city": "Austin, TX"}


def screen(org):
    return reverse("orgs:review", kwargs={"pk": org.pk})


def claimed(org, state="matched", country="US", identifier="990000001", **official):
    return RegistryClaim.objects.create(
        org=org, country=country, identifier=identifier, state=state, **{**OFFICIAL, **official}
    )


@pytest.fixture
def boss(client, django_user_model):
    user = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(user)
    return user


@pytest.fixture
def waiting_org(owner):
    org = services.register(owner, {**DETAILS, "name": "Example Food Bank", "city": "Austin"})
    claimed(org)
    return org


# --- Who may open it -------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["review_queue", "review"])
def test_anonymous_people_are_sent_to_log_in(client, waiting_org, name):
    args = [waiting_org.pk] if name == "review" else []
    response = client.get(reverse(f"orgs:{name}", args=args))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")


@pytest.mark.parametrize("name", ["review_queue", "review"])
def test_a_member_who_is_not_staff_gets_403(client, waiting_org, volunteer_like, name):
    client.force_login(volunteer_like)
    args = [waiting_org.pk] if name == "review" else []
    assert client.get(reverse(f"orgs:{name}", args=args)).status_code == 403


def test_the_registrant_cannot_review_their_own_registration(client, waiting_org, owner):
    client.force_login(owner)
    assert client.get(screen(waiting_org)).status_code == 403
    response = client.post(screen(waiting_org), {"decision": "approved"})
    waiting_org.refresh_from_db()
    assert response.status_code == 403 and waiting_org.status == "pending"


def test_staff_without_the_right_to_change_organizations_get_403(
    client, waiting_org, django_user_model
):
    user = django_user_model.objects.create_user("viewer@example.com", is_staff=True)
    client.force_login(user)
    assert client.get(screen(waiting_org)).status_code == 403
    assert client.post(screen(waiting_org), {"decision": "approved"}).status_code == 403
    waiting_org.refresh_from_db()
    assert waiting_org.status == "pending"


@pytest.fixture
def volunteer_like(django_user_model):
    return django_user_model.objects.create_user("vera@example.com")


def test_an_unknown_registration_is_a_404(client, boss):
    assert client.get(reverse("orgs:review", args=[999999])).status_code == 404


def test_the_page_is_never_indexed_or_cached(client, boss, waiting_org):
    response = client.get(screen(waiting_org))
    assert (
        response["X-Robots-Tag"] == "noindex, nofollow" and "no-store" in response["Cache-Control"]
    )
    assert '<meta name="robots" content="noindex, nofollow">' in response.content.decode()


# --- The evidence beside the claim -----------------------------------------------------------


def test_the_registration_is_shown_beside_what_the_register_says(client, boss, waiting_org):
    html = client.get(screen(waiting_org)).content.decode()
    assert "The registration beside the register" in html
    assert 'class="compare-row is-same"' in html
    assert "They gave" in html and "The register says" in html
    assert "Example Food Bank" in html and "Example Food Bank Inc" in html
    assert "Austin, TX" in html and "990000001" in html
    assert "Source: IRS Publication 78" in html
    assert "does not prove that the registrant represents" in html


def test_rows_say_same_or_differs_for_each_fact(waiting_org):
    verdicts = {row.label: row.verdict for row in review.rows(waiting_org)}
    assert verdicts == {
        "Name": "same", "City": "same", "Country": "same", "EIN": "same", "Register status": "same",
    }  # fmt: skip
    rows = review.rows(waiting_org)
    assert next(r for r in rows if r.label == "Name").register == "Example Food Bank Inc"


def test_a_name_that_is_not_the_registers_is_marked_differs(client, boss, owner):
    org = services.register(owner, {**DETAILS, "name": "Totally Other Charity", "city": "Dallas"})
    claimed(org)
    verdicts = {row.label: row.verdict for row in review.rows(org)}
    assert verdicts["Name"] == "differs" and verdicts["City"] == "differs"
    html = client.get(screen(org)).content.decode()
    assert "Differs: check it" in html and "name differs" in html


def test_the_number_is_called_ein_in_the_united_states_and_amuta_in_israel(
    waiting_org, owner, us_registry, il_registry
):
    us = {row.label for row in review.rows(waiting_org)}
    assert "EIN" in us
    israeli = services.register(
        owner, {**DETAILS, "name": "עמותה", "country": "IL", "city": "חיפה"}
    )
    claimed(
        israeli,
        country="IL",
        identifier="589990019",
        official_name="עמותת דוגמה",
        official_city="חיפה",
    )
    labels = [row.label for row in review.rows(israeli)]
    assert "Amuta number" in labels and "Country" in labels  # fmt: skip


def test_a_number_the_register_does_not_have_is_marked(client, boss, owner):
    org = services.register(owner, {**DETAILS, "name": "Ghost Charity"})
    RegistryClaim.objects.create(org=org, country="US", identifier="990000099", state="unmatched")
    rows = {row.label: row for row in review.rows(org)}
    assert rows["Name"].verdict == "open" and rows["Register status"].register == "Not found"
    assert client.get(screen(org)).status_code == 200


def test_a_registration_with_no_number_has_nothing_to_compare(client, boss, owner):
    org = services.register(owner, {**DETAILS, "name": "Hand Registered", "country": "other"})
    assert review.rows(org) == []
    html = client.get(screen(org)).content.decode()
    assert "No register number was given" in html and "compare-row" not in html


def test_other_registrations_with_the_number_are_listed_with_a_way_to_each(
    client, boss, waiting_org, stranger
):
    rival = services.register(stranger, {**DETAILS, "name": "Shelter Two"})
    claimed(rival)
    html = client.get(screen(waiting_org)).content.decode()
    assert "Other registrations with this number" in html and "Shelter Two" in html
    assert f'href="{screen(rival)}"' in html and "another organization gave this number" in html


def test_the_registrant_is_named_for_staff_only(client, boss, waiting_org, owner):
    html = client.get(screen(waiting_org)).content.decode()
    assert owner.email in html and "Only staff see these addresses" in html


def test_documents_open_as_downloads_and_deleted_ones_say_so(client, boss, waiting_org, owner):
    kept = ClaimDocument.objects.create(
        org=waiting_org, kind="tax", stored_as="abc123", original_name="letter.pdf",
        content_type="pdf", size=2048, uploaded_by=owner,
    )  # fmt: skip
    ClaimDocument.objects.create(
        org=waiting_org, kind="body", stored_as="", original_name="old.pdf",
        content_type="pdf", size=10, purged_at="2035-01-02T00:00:00Z",
    )  # fmt: skip
    html = client.get(screen(waiting_org)).content.decode()
    assert f'href="{reverse("orgs:proof_file", args=[kept.pk])}"' in html and "letter.pdf" in html
    assert "deleted 2035-01-02" in html


# --- Deciding --------------------------------------------------------------------------------


def test_approving_records_who_and_when_and_announces_it(client, boss, waiting_org):
    heard = []

    def listener(sender, org, **kwargs):
        heard.append(org.pk)

    services.approved.connect(listener)
    try:
        response = client.post(screen(waiting_org), {"decision": "approved", "note": "Checked."})
    finally:
        services.approved.disconnect(listener)
    waiting_org.refresh_from_db()
    assert response.status_code == 302 and response["Location"] == screen(waiting_org)
    assert waiting_org.status == "approved" and waiting_org.status_note == "Checked."
    assert waiting_org.reviewed_by == boss and waiting_org.reviewed_at is not None
    assert heard == [waiting_org.pk]


def test_not_approved_needs_a_note_the_team_can_read(client, boss, waiting_org):
    client.post(screen(waiting_org), {"decision": "rejected", "note": "  "})
    waiting_org.refresh_from_db()
    assert waiting_org.status == "pending"  # nothing recorded without a reason
    client.post(screen(waiting_org), {"decision": "rejected", "note": "The name is not yours."})
    waiting_org.refresh_from_db()
    assert waiting_org.status == "rejected" and waiting_org.status_note == "The name is not yours."


def test_a_decision_that_is_not_one_changes_nothing(client, boss, waiting_org):
    for bad in ("closed", "delete", ""):
        client.post(screen(waiting_org), {"decision": bad, "note": "x"})
    waiting_org.refresh_from_db()
    assert waiting_org.status == "pending"


def test_a_second_decision_does_not_overwrite_the_first(client, boss, waiting_org):
    client.post(screen(waiting_org), {"decision": "approved"})
    response = client.post(screen(waiting_org), {"decision": "rejected", "note": "Too late."})
    waiting_org.refresh_from_db()
    assert waiting_org.status == "approved" and waiting_org.status_note == ""
    assert "Someone else already decided" in client.get(response["Location"]).content.decode()


def test_the_note_is_cut_to_the_length_the_team_can_store(client, boss, waiting_org):
    client.post(screen(waiting_org), {"decision": "rejected", "note": "n" * 400})
    waiting_org.refresh_from_db()
    assert len(waiting_org.status_note) == review.NOTE_MAX


def test_a_decided_registration_shows_the_decision_and_no_buttons(client, boss, waiting_org):
    client.post(screen(waiting_org), {"decision": "approved", "note": "Fine."})
    html = client.get(screen(waiting_org)).content.decode()
    assert "Approved on" in html and "boss@example.com" in html and "Note: Fine." in html
    assert 'name="decision"' not in html


def test_the_decision_form_has_a_csrf_token(client, boss, waiting_org):
    assert "csrfmiddlewaretoken" in client.get(screen(waiting_org)).content.decode()


def test_the_dashboard_of_the_team_shows_the_note(client, boss, waiting_org, owner):
    client.post(screen(waiting_org), {"decision": "rejected", "note": "Add your website."})
    client.force_login(owner)
    html = client.get(reverse("orgs:dashboard", kwargs={"org": waiting_org.slug})).content.decode()
    assert "Add your website." in html and "What happens next" not in html


# --- The queue and the admin -----------------------------------------------------------------


def test_the_queue_lists_waiting_registrations_oldest_first_with_their_flags(
    client, boss, waiting_org, owner, stranger
):
    newer = services.register(stranger, {**DETAILS, "name": "Newer Charity", "country": "other"})
    decided = services.register(owner, {**DETAILS, "name": "Decided Charity"})
    services.review(decided, "approved", None)
    html = client.get(reverse("orgs:review_queue")).content.decode()
    assert html.index("Example Food Bank") < html.index("Newer Charity")
    assert (
        "Decided Charity" not in html and "Matched" in html and "No register number given" in html
    )
    assert f'href="{screen(newer)}"' in html


def test_an_empty_queue_says_so(client, boss):
    assert "Nothing is waiting" in client.get(reverse("orgs:review_queue")).content.decode()


def test_the_admin_links_to_the_screen_from_the_list_and_the_edit_form(client, boss, waiting_org):
    change = reverse("admin:orgs_organization_change", args=[waiting_org.pk])
    assert f'href="{screen(waiting_org)}"' in client.get(change).content.decode()
    changelist = client.get(reverse("admin:orgs_organization_changelist")).content.decode()
    assert f'href="{screen(waiting_org)}"' in changelist


def test_a_team_member_cannot_reach_the_screen_even_as_an_admin_role(client, waiting_org, owner):
    team = waiting_org.memberships.model.objects.create(
        org=waiting_org, user=owner.__class__.objects.create_user("zed@example.com"), role="admin"
    )
    client.force_login(team.user)
    assert Membership.objects.filter(org=waiting_org, role="admin").exists()
    assert client.get(screen(waiting_org)).status_code == 403


def test_the_screen_is_english_and_left_to_right_even_at_a_hebrew_address(
    client, boss, waiting_org
):
    html = client.get(f"/he/review/{waiting_org.pk}/").content.decode()
    assert '<html lang="en" dir="ltr">' in html and "The registration beside the register" in html
    assert "Matched" in html  # the register flags are English too
