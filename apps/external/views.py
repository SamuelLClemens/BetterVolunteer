"""The organisation's calendar page: add the calendar address, read it again, stop listing from it. Owners and admins of an approved nonprofit only; a 404 while the switch is off."""

from django import forms
from django.contrib import messages
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_http_methods

from apps.orgs.access import manage
from apps.orgs.services import RuleError
from apps.waitlist import throttle

from . import config, services


class FeedForm(forms.Form):
    url = forms.CharField(
        label=gettext_lazy("Calendar address"),
        max_length=500,
        widget=forms.URLInput(attrs={"autocomplete": "off", "inputmode": "url"}),
        help_text=gettext_lazy(
            "The https address of your public calendar (an .ics link, or webcal://). Google Calendar, Outlook and most volunteer tools give you one."
        ),
    )


def _read_message(request, code):
    if code == "ok":
        messages.success(request, _("Your calendar was read. Its coming days are listed."))
    else:
        messages.error(request, services.explain(code))


@require_http_methods(["GET", "POST"])
@manage
def feed(request, org, mine):
    if not config.enabled():
        raise Http404
    can = services.may_manage(request.user, org)
    source = getattr(org, "calendar_feed", None)
    form = FeedForm(request.POST or None, initial={"url": source.url if source else ""})
    if request.method == "POST":
        if not can and request.POST.get("action") != "remove":
            raise Http404
        try:
            action = request.POST.get("action", "save")
            if action == "remove":
                services.remove(request.user, org)
                messages.success(request, _("Your calendar is no longer listed."))
            elif action == "refresh":
                _read_message(request, services.refresh_now(request.user, org)[1])
            elif form.is_valid():
                _read_message(
                    request, services.save(request.user, org, form.cleaned_data["url"])[1]
                )
            else:
                return render(
                    request,
                    "external/feed.html",
                    {"org": org, "form": form, "can": can, "source": source},
                )
        except RuleError as error:
            messages.error(request, str(error))
        return redirect("external:feed", org=org.slug)
    context = {"org": org, "form": form, "can": can, "source": source}
    return render(request, "external/feed.html", context)


@require_http_methods(["POST"])
def report(request, pk):
    """OF4: "Report a problem" on a day listed elsewhere. Open to anyone (the layer is public), one button, a count only; five a hour from one browser. Back to the page it came from."""
    if not (
        config.anything_on() and throttle.hit("listed-report", throttle.client_of(request), 5, 3600)
    ):
        messages.error(request, _("Too many reports. Please try again later."))
    elif services.report(pk):
        messages.success(request, _("Thank you. We will look at this day."))
    else:
        raise Http404
    back = request.POST.get("next", "")
    ok = url_has_allowed_host_and_scheme(
        back, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return HttpResponseRedirect(back if ok else "/")
