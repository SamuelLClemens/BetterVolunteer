"""Named list pages (PV1b): the member's lists, one list with a box for each connection, and the POSTs that make, fill, rename and delete a list. Only the owner ever reaches a list; anyone else's list, or one that does not exist, is a 404. Plain forms: everything works without JavaScript."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from . import lists, pages
from .connections import RuleError
from .limits import limits
from .views import noindex


def _own_or_404(request, pk):
    try:
        return lists.own(request.user, pk)
    except RuleError:
        raise Http404 from None


@require_safe
@login_required
@never_cache
def index(request):
    context = {"lists": lists.lists_of(request.user), "limits": limits()}
    return noindex(render(request, "audience/lists.html", context))


@require_POST
@login_required
def create(request):
    try:
        named = lists.create(request.user, request.POST.get("name", ""))
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("audience:lists")
    messages.success(request, _("The list was made. Tick who is on it."))
    return redirect("audience:list", pk=named.pk)


@require_safe
@login_required
@never_cache
def detail(request, pk):
    try:
        named, people = pages.list_page(request.user, pk)
    except RuleError:
        raise Http404 from None
    context = {"named": named, "people": people, "limits": limits()}
    return noindex(render(request, "audience/list.html", context))


@require_POST
@login_required
def people(request, pk):
    """Save who is on the list: exactly the boxes ticked."""
    _own_or_404(request, pk)
    try:
        pages.save_people(request.user, pk, request.POST.getlist("people"))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The list was saved."))
    return redirect("audience:list", pk=pk)


@require_POST
@login_required
def rename(request, pk):
    _own_or_404(request, pk)
    try:
        lists.rename(request.user, pk, request.POST.get("name", ""))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The list was renamed."))
    return redirect("audience:list", pk=pk)


@require_POST
@login_required
def delete(request, pk):
    if not lists.delete(request.user, pk):
        raise Http404
    messages.success(
        request,
        _("The list was deleted. Anything you shared only with it is now seen by you alone."),
    )
    return redirect("audience:lists")
