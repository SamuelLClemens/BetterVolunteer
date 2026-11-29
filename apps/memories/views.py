"""The journal pages (JR1): the member's list of entries, writing, editing and deleting an entry, adding and removing photos, choosing who sees an entry, and reading another member's shared entry. Every page answers 404 while its switch is off, for a minor, and to anyone who may not see the entry, so nobody learns that an entry exists. A refused change shows the words again instead of losing them."""

from types import SimpleNamespace

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.audience.lists import lists_of
from apps.profiles import editor
from apps.safety.forms import ReportForm

from . import access, config, reporting, rules, services
from .http import noindex
from .models import Entry
from .services import JournalError

DAY_CHOICES = 60


def _mine(request, pk):
    if not access.may_journal(request.user):
        raise Http404
    return get_object_or_404(Entry.objects.select_related("day", "org"), pk=pk, user=request.user)


def _form_context(request, entry=None, body=None, day=None, org=None):
    user = request.user
    return {
        "entry": entry,
        "body": entry.body if body is None and entry else (body or ""),
        "day_id": (entry.day_id if entry else None) if day is None else day,
        "org_id": (entry.org_id if entry else None) if org is None else org,
        "days": list(rules.verified_days(user)[:DAY_CHOICES]),
        "orgs": list(rules.verified_orgs(user)),
        "max_chars": config.entry_max_chars(),
    }


@login_required
@never_cache
def entries(request):
    """The member's own entries, newest first."""
    if not access.may_journal(request.user):
        raise Http404
    rows = (
        Entry.objects.filter(user=request.user)
        .select_related("day", "org")
        .prefetch_related("photos")
    )
    context = {"entries": rows, "photos_on": access.may_photos(request.user)}
    return noindex(render(request, "memories/list.html", context))


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def new(request):
    """Write a new entry. It starts as Only me."""
    if not access.may_journal(request.user):
        raise Http404
    if request.method == "POST":
        post = request.POST
        try:
            entry = services.create(
                request.user, post.get("body", ""), post.get("day"), post.get("org")
            )
        except JournalError as problem:
            messages.error(request, str(problem))
            context = _form_context(
                request, body=post.get("body", ""), day=post.get("day"), org=post.get("org")
            )
            return noindex(render(request, "memories/form.html", context))
        messages.success(request, _("Saved. Only you can see this entry."))
        return redirect("memories:detail", pk=entry.pk)
    return noindex(render(request, "memories/form.html", _form_context(request)))


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def edit(request, pk):
    """Change the words of an entry and the day or nonprofit it is tied to."""
    entry = _mine(request, pk)
    if request.method == "POST":
        post = request.POST
        try:
            services.update(entry, post.get("body", ""), post.get("day"), post.get("org"))
        except JournalError as problem:
            messages.error(request, str(problem))
            context = _form_context(
                request, entry, body=post.get("body", ""), day=post.get("day"), org=post.get("org")
            )
            return noindex(render(request, "memories/form.html", context))
        messages.success(request, _("Saved."))
        return redirect("memories:detail", pk=entry.pk)
    return noindex(render(request, "memories/form.html", _form_context(request, entry)))


def _owner_page(request, entry):
    user = request.user
    chip = SimpleNamespace(
        audience=entry.audience, lists=set(entry.lists.values_list("pk", flat=True))
    )
    sharing = access.may_share(user)
    context = {
        "entry": entry,
        "photos": list(entry.photos.select_related("image").filter(image__isnull=False)),
        "can_photos": access.may_photos(user),
        "no_photos": rules.no_photos(entry.day),
        "can_share": sharing,
        "choices": editor.choices(user) if sharing else [],
        "my_lists": lists_of(user) if sharing else [],
        "chip": chip,
        "legend": _("Who sees this entry"),
        "photos_may_leave": rules.photos_may_leave_owner(user),
        "photo_max": config.photos_per_entry(),
    }
    return noindex(render(request, "memories/detail.html", context))


def _shared_page(request, entry):
    photos = []
    if config.photos_enabled() and entry.photos_agreed and not rules.no_photos(entry.day):
        photos = list(entry.photos.select_related("image").filter(image__isnull=False))
    context = {"entry": entry, "author": entry.user, "photos": photos}
    return noindex(render(request, "memories/shared.html", context))


@login_required
@never_cache
def detail(request, pk):
    """One entry: the author's page with its tools, or the page of an entry shared with the viewer."""
    entry = get_object_or_404(Entry.objects.select_related("day", "org", "user"), pk=pk)
    if entry.user_id == request.user.pk:
        if not access.may_journal(request.user):
            raise Http404
        return _owner_page(request, entry)
    if not rules.may_view(request.user, entry):
        raise Http404
    return _shared_page(request, entry)


@require_POST
@login_required
@never_cache
def delete(request, pk):
    """Delete an entry and its photos."""
    entry = _mine(request, pk)
    services.delete(entry)
    messages.success(request, _("The entry and its photos are deleted."))
    return redirect("memories:list")


@require_POST
@login_required
@never_cache
def photo_add(request, pk):
    """Add a photo to an entry."""
    entry = _mine(request, pk)
    upload = request.FILES.get("photo")
    if upload is None:
        messages.error(request, _("Choose a photo first."))
    else:
        try:
            services.add_photo(entry, upload, agreed=bool(request.POST.get("agreed")))
        except JournalError as problem:
            messages.error(request, str(problem))
        else:
            messages.success(request, _("Photo added."))
    return redirect("memories:detail", pk=entry.pk)


@require_POST
@login_required
@never_cache
def photo_remove(request, pk, photo):
    """Take one photo out of an entry."""
    entry = _mine(request, pk)
    try:
        services.remove_photo(entry, photo)
    except JournalError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("Photo removed."))
    return redirect("memories:detail", pk=entry.pk)


@require_POST
@login_required
@never_cache
def share(request, pk):
    """Choose who sees an entry."""
    entry = _mine(request, pk)
    try:
        services.share(
            entry,
            request.POST.get("audience", ""),
            request.POST.getlist("lists"),
            agreed=bool(request.POST.get("agreed")),
        )
    except JournalError as problem:
        messages.error(request, str(problem))
    else:
        messages.success(request, _("Saved. Who sees this entry is updated."))
    return redirect("memories:detail", pk=entry.pk)


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def report(request, pk):
    """Report the words of a shared entry. The page says nothing about the entry, and every send ends on the same thanks."""
    entry = Entry.objects.filter(pk=pk).first()
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            if entry is not None:
                reporting.file(
                    request.user, entry, form.cleaned_data["reason"], form.cleaned_data["note"]
                )
        except reporting.TooMany:
            form.add_error(
                None,
                _("You have sent the most reports we take in one day. Please try again tomorrow."),
            )
        except reporting.Refused:
            form.add_error("reason", _("Choose a reason."))
        else:
            return redirect("safety:thanks")
    context = {
        "form": form,
        "title": _("Report this entry"),
        "action": request.path,
        "back": reverse("memories:detail", kwargs={"pk": pk}),
    }
    return render(request, "safety/report.html", context)
