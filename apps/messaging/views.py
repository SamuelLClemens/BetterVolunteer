"""Pages of messaging (slice M2): write to a member or a nonprofit, inbox, sent, one message with Report and Block, and the blocked list. A 404 while the switch is off. Lists follow the visitor's market (M1) and never show the other country."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.core import markets
from apps.orgs.models import Organization
from apps.orgs.registry import listing

from . import config, queue, services
from .forms import MessageForm, ReasonForm
from .views_thread import thread_handle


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
    context = {"form": form, "max_length": config.settings().max_length, "action": request.path}
    return render(request, "messaging/compose.html", context)


@require_http_methods(["GET", "POST"])
@_page
def compose_nonprofit(request, country, number):
    """Write to a nonprofit of the register (an unclaimed page's address carries its public register number)."""
    _guard(request)
    found = listing.lookup(country, number)
    if found is None or found[1].public:
        raise Http404
    adapter, match = found
    return _write(request, adapter.country, match.identifier, match.name)


@require_http_methods(["GET", "POST"])
@_page
def compose_org(request, org):
    """Write to a claimed, approved nonprofit by its own address (the page never carries the full register number)."""
    _guard(request)
    row = Organization.objects.filter(slug=org, kind="nonprofit", status="approved").first()
    claim = getattr(row, "registry_claim", None)
    if claim is None:
        raise Http404
    return _write(request, claim.country, claim.identifier, row.name)


def _write(request, country, identifier, name):
    """Queue a message for a register entry (released at once when its nonprofit is claimed and approved). Only in the visitor's own market."""
    market = markets.of(request)
    if country != market:
        raise Http404
    target = services.org_target(country, identifier)
    if request.method == "POST":
        form = MessageForm(request.POST)
        form.is_valid()
        body = form.cleaned_data.get("body", "")
        if request.POST.get("action") == "draft":
            services.save_draft(request.user, target, body)
            messages.success(request, _("Your draft is saved."))
            return redirect(request.path)
        try:
            org = queue.write(request.user, country, identifier, name, body, market)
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
            if org is None:
                queue.try_invite(country, identifier)
                messages.success(
                    request,
                    _(
                        "Your message is waiting. This nonprofit has not joined yet; when it does, its team will be able to read it."
                    ),
                )
            else:
                messages.success(request, _("Your message was sent to the team of this nonprofit."))
            return redirect(_after(org, country, identifier))
    else:
        form = MessageForm(initial={"body": services.draft_for(request.user, target)})
    context = {
        "form": form,
        "max_length": config.settings().max_length,
        "org_name": name,
        "action": request.path,
    }
    return render(request, "messaging/compose.html", context)


def _after(org, country, identifier):
    """Back to the nonprofit's page, where the person started."""
    return (
        org.get_absolute_url()
        if org is not None
        else reverse("orgs:listed", kwargs={"country": country, "number": identifier})
    )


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
    other = message.recipient if mine else message.sender
    context = {
        "message": message,
        "mine": mine,
        "form": None if mine else ReasonForm(),
        "thread_handle": thread_handle(request.user, other, message.market),
    }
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


@require_POST
@_page
def block_profile(request, handle):
    """Block a member from their public profile (E3b); the same rule and words as blocking from a message."""
    _guard(request)
    try:
        services.block_member(request.user, handle, markets.of(request))
    except services.NotFound:
        raise Http404 from None
    messages.success(request, _("Done. You will not receive messages from this member again."))
    return redirect("messaging:blocked")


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
