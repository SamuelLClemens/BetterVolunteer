"""Documents for the reviewer (G1c): a church or public agency adds proof while its registration waits; staff open it as a download; nobody else can."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from . import documents, services
from .access import manage
from .forms import ClaimDocumentForm
from .models import ClaimDocument

log = logging.getLogger(__name__)


@require_http_methods(["GET", "POST"])
@manage
def proof(request, org, mine):
    """Show who you are. Owners and admins add documents; the rest of the team reads the list. 404 where private storage is not set up or the organization is not a nonprofit."""
    if not documents.enabled() or org.kind != "nonprofit":
        raise Http404
    can_add = services.may_edit(mine.role) and documents.open_for(org)
    form = ClaimDocumentForm(request.POST or None, request.FILES or None) if can_add else None
    if request.method == "POST":
        if not can_add:
            raise PermissionDenied
        if form.is_valid():
            try:
                documents.add(
                    org, request.user, form.cleaned_data["document"], form.cleaned_data["kind"]
                )
            except documents.DocumentError as error:
                form.add_error("document", str(error))
            else:
                messages.success(
                    request, _("Your document was added. Only our review team can open it.")
                )
                return redirect("orgs:proof", org=org.slug)
    rows = org.documents.all()
    context = {
        "org": org,
        "form": form,
        "rows": rows,
        "can_edit": services.may_edit(mine.role),
        "waiting": org.status == "pending",
        "full": len(rows) >= documents.MAX_PER_ORG,
    }
    return render(request, "orgs/proof.html", context)


@require_POST
@manage
def delete(request, org, mine, pk):
    """Take a document back: its file and row go. Owners and admins, only while the registration waits."""
    if not services.may_edit(mine.role) or not documents.open_for(org):
        raise PermissionDenied
    doc = get_object_or_404(org.documents, pk=pk)  # another organization's document is a 404
    doc.delete()  # the post_delete signal takes the file
    messages.success(request, _("The document was taken back and deleted."))
    return redirect("orgs:proof", org=org.slug)


@require_safe
@never_cache
def file(request, pk):
    """Staff only: the document as a download (never inline, never indexed). Anyone else is told there is nothing here."""
    if not request.user.has_perm("orgs.view_claimdocument"):
        raise Http404
    doc = get_object_or_404(ClaimDocument, pk=pk)
    if not doc.stored_as:
        raise Http404
    try:
        handle = documents.open_file(doc)
    except FileNotFoundError as error:
        raise Http404 from error
    log.info("claim document %s opened by staff %s", doc.pk, request.user.pk)
    name = f"claim-{doc.pk}{documents.EXTENSIONS.get(doc.content_type, '')}"
    response = FileResponse(
        handle, as_attachment=True, filename=name, content_type=doc.content_type
    )
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
