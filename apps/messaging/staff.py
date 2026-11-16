"""The staff queue of message reports (MS1): open reports, oldest first, each with "Hide this member's sending", "Reviewed, no action" and, for a member already hidden, "Show sending again". Staff with the right to change message reports only; never cached, never indexed."""

from functools import wraps

from django.contrib.auth import get_user_model
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import config, hiding
from .models import MessageReport

RIGHT = "messaging.change_messagereport"


def staff_only(view):
    """Signed in, staff, and with the right to change message reports. A visitor is sent to log in; anyone else gets 403."""

    @wraps(view)
    @never_cache
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), reverse("accounts:login"))
        if not (request.user.is_staff and request.user.has_perm(RIGHT)):
            raise PermissionDenied
        response = view(request, *args, **kwargs)
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response

    return wrapper


@staff_only
def queue(request):
    hidden = set(hiding.hidden_ids())
    reasons = config.settings().reasons
    rows = [
        {
            "report": report,
            "reason": gettext(reasons.get(report.reason, report.reason)),
            "text": report.message.body[:300],
            "sender": report.message.sender,
            "sender_hidden": report.message.sender_id in hidden,
        }
        for report in hiding.open_reports()[:200]
    ]
    return render(
        request,
        "messaging/staff.html",
        {"rows": rows, "hidden_members": hiding.hidden_members()},
    )


@staff_only
@require_POST
def hide_sending(request, pk):
    report = get_object_or_404(MessageReport, pk=pk)
    hiding.hide_for_report(report, request.user)
    return redirect("messaging:staff")


@staff_only
@require_POST
def review_report(request, pk):
    report = get_object_or_404(MessageReport, pk=pk)
    hiding.settle(report, request.user, "reviewed")
    return redirect("messaging:staff")


@staff_only
@require_POST
def show_sending(request, pk):
    member = get_object_or_404(get_user_model(), pk=pk)
    hiding.show(member, request.user)
    return redirect("messaging:staff")
