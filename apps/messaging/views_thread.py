"""The conversation page of messaging (slice CH3): one thread with one member and a reply box. Sends through the same rules as the write page. A 404 while the switch is off."""

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.core import markets
from apps.profiles.models import Profile

from . import config, services
from .forms import MessageForm


def _guard(request):
    if not services.may_send(request.user):
        raise Http404


def _page(view):
    return login_required(never_cache(view))


def thread_handle(user, other, market):
    """The handle to open a conversation with `other`, or None when the rules would not let `user` write to them."""
    if other is None:
        return None
    profile = Profile.objects.filter(user=other).first()  # read only: a page view makes no profile
    if profile is None:
        return None
    try:
        services.recipient_for(user, profile.handle, market)
    except services.NotFound:
        return None
    return profile.handle


@require_http_methods(["GET", "POST"])
@_page
def conversation(request, handle):
    """One thread with one member: both directions oldest to newest and a reply box (CH3). It sends through the same rules as the write page, so the cap, the silent block and the drafts hold."""
    _guard(request)
    market = markets.of(request)
    try:
        other = services.recipient_for(request.user, handle, market)
    except services.NotFound:
        raise Http404 from None
    target = services.member_target(handle)
    form = None
    if request.method == "POST":
        if services.has_blocked(request.user, other):
            raise Http404
        form = MessageForm(request.POST)
        form.is_valid()
        try:
            services.send(request.user, handle, form.cleaned_data.get("body", ""), market)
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
            return redirect(request.path)
    services.mark_thread_read(request.user, other, market)
    if form is None:
        form = MessageForm(initial={"body": services.draft_for(request.user, target)})
    context = {
        "rows": services.thread(request.user, other, market),
        "other": other,
        "form": form,
        "max_length": config.settings().max_length,
        "i_blocked": services.has_blocked(request.user, other),
        "action": request.path,
    }
    return render(request, "messaging/conversation.html", context)
