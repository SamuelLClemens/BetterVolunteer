"""Claim documents (G1c): what a church or public agency shows the reviewer. Checked by content, kept in private storage, deleted when the claim is decided."""

import logging
import re
import uuid
from pathlib import PurePath

from django.conf import settings
from django.core.files.storage import storages
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import DOCUMENT_KINDS, ClaimDocument, Organization, RegistryClaim

log = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_PER_ORG = 3  # with MAX_OWNED organizations a person holds at most 75 MB waiting
SIGNATURES = (  # what the first bytes of a real file say; the browser's word and the file name decide nothing
    (b"%PDF-", "application/pdf", ".pdf"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
)
EXTENSIONS = {mime: ext for _head, mime, ext in SIGNATURES}
KINDS = {code for code, _label in DOCUMENT_KINDS}


class DocumentError(Exception):
    """A document the rules refuse; the message is meant for the person."""


def enabled():
    """The step exists only where private storage is configured: `STORAGES["claim_documents"]` (dev.py now; production waits for a private bucket, docs/HANDOFF.md)."""
    return "claim_documents" in settings.STORAGES


def _storage():
    return storages["claim_documents"]


def open_for(org):
    """Documents can be added and taken back only while a nonprofit's registration waits for the reviewer."""
    return enabled() and org.kind == "nonprofit" and org.status == "pending"


def asked(org):
    """Point the registrant at the document step: a waiting nonprofit the register did not match (churches and public agencies are in no register)."""
    return open_for(org) and not RegistryClaim.objects.filter(org=org, state="matched").exists()


def check(upload):
    """The file's type by its first bytes, or `DocumentError`: only a PDF, JPG or PNG up to 5 MB."""
    if upload.size > MAX_BYTES:
        raise DocumentError(_("The file is larger than 5 MB. Send a smaller scan or photo."))
    head = upload.read(8)
    upload.seek(0)
    for signature, mime, ext in SIGNATURES:
        if head.startswith(signature):
            return mime, ext
    raise DocumentError(_("Use a PDF, JPG or PNG file."))


def clean_name(name):
    """The name the person gave, safe to show: no folders, no control or markup characters."""
    base = PurePath(str(name).replace("\\", "/")).name
    return (re.sub(r"[^\w.\- ]", "", base).strip() or "document")[:120]


def add(org, user, upload, kind):
    """Keep one document for the reviewer. Serialised per organization so two uploads cannot pass the limit together."""
    mime, ext = check(upload)
    if kind not in KINDS:
        raise DocumentError(_("Choose what the document is."))
    with transaction.atomic():
        locked = Organization.objects.select_for_update().get(pk=org.pk)
        if not open_for(locked):
            raise DocumentError(
                _("Documents can only be added while your registration is waiting.")
            )
        if locked.documents.count() >= MAX_PER_ORG:
            raise DocumentError(
                _("You have added the most we accept (3). Take one back to add another.")
            )
        stored = _storage().save(f"claims/{uuid.uuid4().hex}{ext}", upload)
        try:
            return ClaimDocument.objects.create(
                org=locked,
                kind=kind,
                stored_as=stored,
                original_name=clean_name(upload.name),
                content_type=mime,
                size=upload.size,
                uploaded_by=user,
            )
        except Exception:
            delete_file(stored)
            raise


def delete_file(name):
    """Delete the stored bytes; a failure is logged and the caller carries on (the row keeps its name so a later purge retries)."""
    try:
        _storage().delete(name)
    except Exception:  # noqa: BLE001  (storage errors vary by backend; never block a decision on one)
        log.exception("claim document file could not be deleted")
        return False
    return True


def purge(org):
    """The claim is decided: delete every file and keep each row as the record (kind, size, who and when)."""
    now = timezone.now()
    for doc in org.documents.exclude(stored_as=""):
        if delete_file(doc.stored_as):
            doc.stored_as, doc.purged_at = "", now
            doc.save(update_fields=["stored_as", "purged_at"])


def open_file(doc):
    """The stored bytes for the staff download."""
    return _storage().open(doc.stored_as, "rb")


def export(user):
    """Part of "Download my data": what this person gave the reviewer (never the files themselves)."""
    rows = ClaimDocument.objects.filter(uploaded_by=user).select_related("org")
    return [
        {
            "organization": doc.org.name,
            "kind": doc.kind,
            "name": doc.original_name,
            "size": doc.size,
            "uploaded": doc.uploaded_at.isoformat(),
            "deleted": doc.purged_at.isoformat() if doc.purged_at else None,
        }
        for doc in rows
    ]
