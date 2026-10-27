"""Document claim tests (G1c), files: taking one back, the staff-only download, deletion when the claim is decided, the admin list, the data export and account deletion."""

from types import SimpleNamespace

import pytest
from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.orgs import documents, services
from apps.orgs.models import ClaimDocument, Membership, Organization

from .conftest import CHURCH, PDF, stored, url

pytestmark = pytest.mark.usefixtures("private_folder")


@pytest.fixture
def boss(django_user_model):
    return django_user_model.objects.create_superuser("boss@example.com")


@pytest.fixture
def doc(waiting, owner):
    return documents.add(waiting, owner, SimpleUploadedFile("Letter.pdf", PDF), "tax")


# --- Taking one back ---------------------------------------------------------------------------


def test_the_owner_takes_a_document_back_and_the_file_goes(
    client, waiting, owner, doc, private_folder
):
    client.force_login(owner)
    assert stored(private_folder)
    response = client.post(url("proof_delete", waiting, pk=doc.pk))
    assert response.status_code == 302
    assert ClaimDocument.objects.count() == 0 and stored(private_folder) == []


def test_only_owners_and_admins_take_back_and_never_by_get(
    client, waiting, doc, coordinator, admin_user
):
    client.force_login(coordinator)
    assert client.post(url("proof_delete", waiting, pk=doc.pk)).status_code == 403
    client.force_login(admin_user)
    assert client.get(url("proof_delete", waiting, pk=doc.pk)).status_code == 405
    assert ClaimDocument.objects.count() == 1


def test_a_stranger_cannot_reach_it_and_another_organizations_id_is_a_404(
    client, waiting, doc, stranger, other_org, owner, django_user_model
):
    client.force_login(stranger)
    assert client.post(url("proof_delete", waiting, pk=doc.pk)).status_code == 404
    mine = services.register(stranger, {**CHURCH, "name": "Second Chapel"})
    assert (
        client.post(url("proof_delete", mine, pk=doc.pk)).status_code == 404
    )  # an id from the other church
    assert ClaimDocument.objects.count() == 1


def test_a_decided_registration_keeps_its_record(client, waiting, owner, doc):
    services.review(waiting, "rejected", None, "Not enough")
    client.force_login(owner)
    assert client.post(url("proof_delete", waiting, pk=doc.pk)).status_code == 403
    assert ClaimDocument.objects.count() == 1


# --- The staff-only download -------------------------------------------------------------------


def test_staff_download_the_file_as_an_attachment(client, boss, doc):
    client.force_login(boss)
    response = client.get(reverse("orgs:proof_file", args=[doc.pk]))
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == PDF
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == f'attachment; filename="claim-{doc.pk}.pdf"'
    assert response["Content-Security-Policy"] == "sandbox; default-src 'none'"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in response["Cache-Control"] and "noindex" in response["X-Robots-Tag"]


def test_everyone_else_is_told_there_is_nothing_there(
    client, doc, owner, admin_user, django_user_model
):
    link = reverse("orgs:proof_file", args=[doc.pk])
    assert client.get(link).status_code == 404  # signed out
    for person in (
        owner,
        admin_user,
        django_user_model.objects.create_user("clerk@example.com", is_staff=True),
    ):
        client.force_login(person)
        assert client.get(link).status_code == 404  # on the team, or staff without the permission
    assert client.post(link).status_code in (404, 405)


def test_a_deleted_or_missing_file_is_a_404(client, boss, doc, private_folder):
    client.force_login(boss)
    link = reverse("orgs:proof_file", args=[doc.pk])
    (private_folder / doc.stored_as).unlink()
    assert client.get(link).status_code == 404
    assert client.get(reverse("orgs:proof_file", args=[doc.pk + 99])).status_code == 404


# --- Deleted when the claim is decided ---------------------------------------------------------


@pytest.mark.parametrize("status", ["approved", "rejected", "closed"])
def test_a_decision_deletes_the_file_and_keeps_the_record(waiting, doc, private_folder, status):
    services.review(waiting, status, None)
    doc.refresh_from_db()
    assert stored(private_folder) == []
    assert doc.stored_as == "" and doc.purged_at is not None
    assert (doc.kind, doc.original_name, doc.size) == ("tax", "Letter.pdf", len(PDF))


def test_a_waiting_registration_keeps_its_file(waiting, doc, private_folder):
    services.review(waiting, "pending", None)
    assert len(stored(private_folder)) == 1


def test_a_decision_made_on_the_admin_form_deletes_too(rf, boss, waiting, doc, private_folder):
    waiting.status = "approved"
    form = SimpleNamespace(changed_data=["status"])
    request = rf.post("/")
    request.user = boss
    admin.site._registry[Organization].save_model(request, waiting, form, True)
    assert stored(private_folder) == []


def test_a_failing_storage_does_not_block_the_decision(waiting, doc, monkeypatch, private_folder):
    monkeypatch.setattr(
        documents, "_storage", lambda: (_ for _ in ()).throw(OSError("bucket down"))
    )
    services.review(waiting, "approved", None)
    waiting.refresh_from_db()
    doc.refresh_from_db()
    assert waiting.status == "approved"
    assert doc.stored_as and doc.purged_at is None  # kept, so a later purge retries
    monkeypatch.undo()
    documents.purge(waiting)
    doc.refresh_from_db()
    assert doc.stored_as == "" and stored(private_folder) == []


def test_the_admin_lists_documents_with_a_download_link_and_no_file_path(
    client, boss, waiting, doc
):
    client.force_login(boss)
    page = client.get(reverse("admin:orgs_organization_change", args=[waiting.pk])).content.decode()
    assert reverse("orgs:proof_file", args=[doc.pk]) in page
    assert "Letter.pdf" in page and doc.stored_as not in page


# --- The person's data ---------------------------------------------------------------------------


def test_the_export_lists_what_was_given_but_never_the_file(owner, doc):
    row = services.export(owner)["documents"][0]
    assert row["name"] == "Letter.pdf" and row["kind"] == "tax" and row["deleted"] is None
    assert doc.stored_as not in str(row)


def test_deleting_the_account_deletes_what_the_person_gave(waiting, doc, owner, private_folder):
    owner.delete()  # another member inherits the church; the proof does not stay behind
    assert Organization.objects.filter(pk=waiting.pk).exists()
    assert ClaimDocument.objects.count() == 0 and stored(private_folder) == []


def test_deleting_the_last_account_closes_the_church_and_leaves_no_file(owner, doc, private_folder):
    solo = services.register(owner, {**CHURCH, "name": "Solo Chapel"})
    documents.add(solo, owner, SimpleUploadedFile("b.pdf", PDF), "other")
    Membership.objects.filter(org=doc.org).exclude(user=owner).delete()
    owner.delete()
    assert stored(private_folder) == [] and ClaimDocument.objects.count() == 0


def test_deleting_an_organization_takes_its_files(waiting, doc, private_folder):
    waiting.delete()
    assert stored(private_folder) == []
