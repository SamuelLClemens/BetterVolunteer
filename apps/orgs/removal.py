"""Ask for the imported details of an unclaimed page to be removed (R3). A plain form, no account: the request is kept for staff, who hide the details in the admin (`RemovalRequest`, action "Hide imported details"). Same limits and honeypot as the other open forms."""

from django import forms
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.waitlist import throttle
from apps.waitlist.views import HONEYPOT, TOO_MANY

from .models import RemovalRequest
from .registry import listing


class RemovalForm(forms.Form):
    note = forms.CharField(
        label=_("What should be removed, and why? (optional)"),
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    email = forms.EmailField(
        label=_("Email address, only if you want an answer (optional)"),
        max_length=254,
        required=False,
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


@require_http_methods(["GET", "POST"])
@never_cache
def ask(request, country, number):
    """The form, and its thanks. A number that is not an active entry is a 404; a claimed page sends its owner's controls instead."""
    found = listing.lookup(country, number)
    if found is None:
        raise Http404
    adapter, match = found
    country, identifier = adapter.country, match.identifier
    claimed, org = listing.state(country, identifier)
    if org is not None:
        return redirect(org)
    form, status, sent = RemovalForm(request.POST or None), 200, False
    if request.method == "POST":
        if request.POST.get(HONEYPOT):
            throttle.trapped(request)
            sent = True  # a script gets the usual answer and nothing is kept
        elif not throttle.client_ok(request, "removal"):
            form.add_error(None, TOO_MANY)
            status = 429
        elif form.is_valid():
            RemovalRequest.objects.create(
                country=country,
                identifier=identifier,
                note=" ".join(form.cleaned_data["note"].split()),
                email=form.cleaned_data["email"],
            )
            sent = True
    context = {
        "form": form,
        "sent": sent,
        "match": match,
        "honeypot": HONEYPOT,
        "country": country,
        "number": identifier,
    }
    response = render(request, "orgs/removal.html", context, status=status)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
