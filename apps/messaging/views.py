"""Pages of messaging (slice M2): write to a member, inbox, sent, one message with Report and Block, and the blocked list. A 404 while the switch is off. Lists follow the visitor's market (M1) and never show the other country."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.core import markets

from . import config, services
from .forms import MessageForm, ReasonForm


def _guard(request):
    """The switch, then a verified address; anything else is a 404 (the pages do not exist for them)."""
    if not services.may_send(request.user):
        raise Http404


def _page(view):
    return login_required(never_cache(view))


@require_http_methods(["GET", "POST"])
@_page
def compose(request, handle):
    _guard(request)
    market = markets.of(request)
    try:
        services.recipient_for(request.user, handle, market)
    except services.NotFound:
        raise Http404 from None
    target = services.member_target(handle)
    if request.method == "POST":
        form = MessageForm(request.POST)
        form.is_valid()
        body = form.cleaned_data.get("body", "")
        if request.POST.get("action") == "draft":
            services.save_draft(request.user, target, body)
            messages.success(request, _("Your draft is saved."))
            return redirect(request.path)
        try:
            services.send(request.user, handle, body, market)
        except services.Refused as problem:
            form.add_error(None, str(problem))
        except services.TooMany:
            form.add_error(
                None,
                _(
                    "You have sent the most messages we take in one day. Your words are kept as a draft; please try again tomorrow."
                ),
            )
        except services.NotFound:
            raise Http404 from None
        else:
            messages.success(request, _("Your message was sent."))
            return redirect("messaging:sent")
    else:
        form = MessageForm(initial={"body": services.draft_for(request.user, target)})
    context = {"form": form, "max_length": config.settings().max_length, "handle": handle}
    return render(request, "messaging/compose.html", context)


def _list(request, rows, kind):
    return render(request, "messaging/list.html", {"rows": rows[:100], "kind": kind})


@require_safe
@_page
def inbox(request):
    _guard(request)
    market = markets.of(request)
    return _list(request, services.inbox(request.user, market), "inbox")


@require_safe
@_page
def sent(request):
    _guard(request)
    return _list(request, services.sent(request.user, markets.of(request)), "sent")


@require_safe
@_page
def detail(request, pk):
    _guard(request)
    try:
        message = services.open_message(request.user, pk)
    except services.NotFound:
        raise Http404 from None
    mine = message.sender_id == request.user.pk
    if message.market != markets.of(request):
        raise Http404
    context = {"message": message, "mine": mine, "form": None if mine else ReasonForm()}
    return render(request, "messaging/detail.html", context)


@require_POST
@_page
def report(request, pk):
    _guard(request)
    form = ReasonForm(request.POST)
    try:
        if not form.is_valid():
            raise services.Refused(_("Choose a reason."))
        services.report(request.user, pk, form.cleaned_data["reason"])
    except services.Refused as problem:
        messages.error(request, str(problem))
        return redirect("messaging:detail", pk=pk)
    except services.NotFound:
        raise Http404 from None
    messages.success(request, _("Thank you. Our team reads the reports we receive."))
    return redirect("messaging:inbox")


@require_POST
@_page
def block(request, pk):
    _guard(request)
    try:
        services.block_sender(request.user, pk)
    except services.NotFound:
        raise Http404 from None
    messages.success(request, _("Done. You will not receive messages from this member again."))
    return redirect("messaging:inbox")


@require_safe
@_page
def blocked(request):
    _guard(request)
    return render(request, "messaging/blocked.html", {"rows": services.blocked_list(request.user)})


@require_POST
@_page
def unblock(request, pk):
    _guard(request)
    services.unblock(request.user, pk)
    messages.success(request, _("Done. This member can write to you again."))
    return redirect("messaging:blocked")
