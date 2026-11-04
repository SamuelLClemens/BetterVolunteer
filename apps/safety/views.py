"""Report pages (E3a): the form for a profile (`/u/<handle>/report/`) or an image, the POST that files a report and the one neutral thanks every send ends on. The form page says nothing about the item, so it is the same for every handle or key."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from . import reports
from .forms import ReportForm
from .models import IMAGE, PROFILE


def _report(request, kind, ref, title, back):
    """Show the form, or file the report and send the member to the thanks page whatever came of it."""
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            reports.file(
                request.user, kind, ref, form.cleaned_data["reason"], form.cleaned_data["note"]
            )
        except reports.TooMany:
            form.add_error(
                None,
                _("You have sent the most reports we take in one day. Please try again tomorrow."),
            )
        else:
            return redirect("safety:thanks")
    context = {"form": form, "title": title, "action": request.path, "back": back}
    return render(request, "safety/report.html", context)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def report_profile(request, handle):
    """Report a profile by its public handle."""
    back = reverse("profiles:detail", kwargs={"handle": handle})
    return _report(request, PROFILE, handle, _("Report this profile"), back)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def report_image(request, key):
    """Report an image by its key. No public page shows images yet; E1b places the button that posts here."""
    return _report(request, IMAGE, key, _("Report this image"), "")


@require_safe
@login_required
@never_cache
def thanks(request):
    """The same words after every send: recorded or not, theirs or not, there or not."""
    return render(request, "safety/thanks.html")
