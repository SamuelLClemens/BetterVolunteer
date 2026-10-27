"""Document claim tests (G1c): who may add proof, what is accepted (by content, size and count), and where the step shows or stays off."""

import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.orgs import documents, services
from apps.orgs.models import ClaimDocument, RegistryClaim

from .conftest import CHURCH, DETAILS, PDF, stored, url

pytestmark = pytest.mark.usefixtures("private_folder")
PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic"
JPG = b"\xff\xd8\xff\xe0" + b"synthetic"


def upload(body=PDF, name="letter.pdf", kind="tax"):
    return {"kind": kind, "document": SimpleUploadedFile(name, body)}


# --- Who may add -------------------------------------------------------------------------------


def test_visitors_are_sent_to_log_in(client, waiting):
    assert client.get(url("proof", waiting)).status_code == 302
    assert client.post(url("proof", waiting), upload()).status_code == 302
    assert ClaimDocument.objects.count() == 0


def test_another_organizations_people_find_nothing(client, waiting, other_org, stranger):
    client.force_login(stranger)  # runs a different organization
    assert client.get(url("proof", waiting)).status_code == 404
    assert client.post(url("proof", waiting), upload()).status_code == 404
    assert ClaimDocument.objects.count() == 0


@pytest.mark.parametrize("who", ["owner", "admin_user"])
def test_owners_and_admins_add_a_document(client, waiting, request, who, private_folder):
    client.force_login(request.getfixturevalue(who))
    response = client.post(url("proof", waiting), upload())
    assert response.status_code == 302
    doc = ClaimDocument.objects.get()
    assert (doc.org, doc.kind, doc.content_type, doc.size) == (
        waiting,
        "tax",
        "application/pdf",
        len(PDF),
    )
    assert re.fullmatch(r"claims/[0-9a-f]{32}\.pdf", doc.stored_as)
    assert stored(private_folder) == [doc.stored_as.split("/")[1]]
    page = client.get(url("proof", waiting)).content.decode()
    assert "letter.pdf" in page and "Take it back" in page


@pytest.mark.parametrize("who", ["coordinator", "staff_user"])
def test_the_rest_of_the_team_only_reads(client, waiting, request, who):
    client.force_login(request.getfixturevalue(who))
    page = client.get(url("proof", waiting))
    assert page.status_code == 200
    assert b'name="document"' not in page.content
    assert client.post(url("proof", waiting), upload()).status_code == 403
    assert ClaimDocument.objects.count() == 0


# --- What is accepted --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "name", "ext"),
    [(PDF, "a.pdf", ".pdf"), (PNG, "b.pdf", ".png"), (JPG, "c.png", ".jpg")],
)
def test_the_type_comes_from_the_bytes_not_the_name(client, waiting, owner, body, name, ext):
    client.force_login(owner)
    client.post(url("proof", waiting), upload(body, name))
    assert ClaimDocument.objects.get().stored_as.endswith(ext)


@pytest.mark.parametrize(
    "body", [b"plain text", b"<html><script>alert(1)</script>", b"PK\x03\x04zip"]
)
def test_other_content_is_refused_even_with_a_good_name(
    client, waiting, owner, body, private_folder
):
    client.force_login(owner)
    response = client.post(url("proof", waiting), upload(body, "letter.pdf"))
    assert response.status_code == 200
    assert "Use a PDF, JPG or PNG file." in response.content.decode()
    assert ClaimDocument.objects.count() == 0 and stored(private_folder) == []


def test_the_size_limit_is_five_megabytes(client, waiting, owner, private_folder):
    client.force_login(owner)
    big = b"%PDF-" + b"0" * documents.MAX_BYTES  # one byte over
    response = client.post(url("proof", waiting), upload(big))
    assert "larger than 5 MB" in response.content.decode()
    assert stored(private_folder) == []
    edge = b"%PDF-" + b"0" * (documents.MAX_BYTES - 5)  # exactly at the limit
    assert client.post(url("proof", waiting), upload(edge)).status_code == 302


def test_an_empty_file_is_refused(client, waiting, owner):
    client.force_login(owner)
    response = client.post(url("proof", waiting), upload(b""))
    assert response.status_code == 200 and ClaimDocument.objects.count() == 0


def test_no_more_than_three_and_a_kind_must_be_one_of_ours(client, waiting, owner):
    client.force_login(owner)
    for _ in range(3):
        assert client.post(url("proof", waiting), upload()).status_code == 302
    response = client.post(url("proof", waiting), upload())
    assert "the most we accept" in response.content.decode()
    assert ClaimDocument.objects.count() == 3
    with pytest.raises(documents.DocumentError):
        documents.add(
            waiting, owner, SimpleUploadedFile("x.pdf", PDF), "passport"
        )  # not a kind we ask for


def test_a_name_with_folders_or_markup_is_cleaned_and_never_a_path(
    client, waiting, owner, private_folder
):
    client.force_login(owner)
    client.post(url("proof", waiting), upload(name="../../etc/<script>x</script>letter.pdf"))
    doc = ClaimDocument.objects.get()
    assert "/" not in doc.original_name and "<" not in doc.original_name
    assert re.fullmatch(r"claims/[0-9a-f]{32}\.pdf", doc.stored_as)
    assert not (private_folder.parent / "etc").exists()


# --- Where the step shows or stays off ---------------------------------------------------------


def test_a_decided_registration_cannot_take_more(client, waiting, owner):
    services.review(waiting, "approved", None)
    client.force_login(owner)
    page = client.get(url("proof", waiting))
    assert page.status_code == 200 and b'name="document"' not in page.content
    assert client.post(url("proof", waiting), upload()).status_code == 403


def test_a_business_has_no_such_step(client, owner):
    business = services.register(owner, {**DETAILS, "kind": "business", "name": "Corner Shop"})
    client.force_login(owner)
    assert client.get(url("proof", business)).status_code == 404


def test_the_step_is_off_where_no_private_storage_is_set_up(client, waiting, owner, settings):
    settings.STORAGES = {k: v for k, v in settings.STORAGES.items() if k != "claim_documents"}
    client.force_login(owner)
    assert client.get(url("proof", waiting)).status_code == 404
    assert client.post(url("proof", waiting), upload()).status_code == 404
    assert not documents.asked(waiting)
    response = client.post(url("new"), {**CHURCH, "name": "Other Chapel"})
    assert response["Location"].endswith("/manage/")  # no proof step: straight to the dashboard


def test_a_church_is_sent_to_the_proof_step_after_registering(client, stranger):
    client.force_login(stranger)
    response = client.post(url("new"), CHURCH)
    assert response["Location"].endswith("/manage/proof/")


def test_a_register_match_does_not_ask_for_a_document(waiting):
    assert documents.asked(waiting)
    RegistryClaim.objects.create(org=waiting, country="US", identifier="990000001", state="matched")
    assert not documents.asked(waiting)


def test_the_dashboard_asks_owners_and_admins_only(client, waiting, owner, coordinator):
    client.force_login(owner)
    assert "Add a document" in client.get(url("dashboard", waiting)).content.decode()
    client.force_login(coordinator)
    assert "Add a document" not in client.get(url("dashboard", waiting)).content.decode()


def test_the_dashboard_card_changes_once_a_document_is_in(client, waiting, owner):
    client.force_login(owner)
    client.post(url("proof", waiting), upload())
    page = client.get(url("dashboard", waiting)).content.decode()
    assert "We have your document" in page and "See your documents" in page
