"""The volunteer's side: read a nonprofit's reviews, write or withdraw your own, rate the coordinators who verified your hours, report a review, and answer the endorsements written about you."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.orgs.models import Organization
from apps.orgs.services import RuleError

from . import endorse, services
from .forms import RatingForm, ReportForm, ReviewForm
from .models import ASPECTS, REPORT_REASONS, Endorsement, Review


def _nonprofit(slug):
    """Only approved nonprofits have review pages; anything else looks like it does not exist."""
    org = get_object_or_404(Organization, slug=slug, kind="nonprofit")
    if not org.is_approved:
        raise Http404
    return org


@require_safe
def reviews(request, org):
    """Everyone may read a nonprofit's reviews: the figures, then each review with the nonprofit's reply."""
    org = _nonprofit(org)
    user = request.user
    context = {
        "org": org,
        "summary": services.summary(org),
        "approval": services.approval(org),
        "reviews": services.public_reviews(org),
        "reasons": REPORT_REASONS,
        "can_write": user.is_authenticated and services.standing_block(user, org) is None,
    }
    return render(request, "ratings/reviews.html", context)


def _initial(review):
    """The review form's starting values: the person's earlier review, or nothing."""
    if review is None:
        return None
    marks = {name: getattr(review, name) for name, _label in ASPECTS}
    return {"stars": review.stars, "body": review.body, **marks}


def _rating_forms(user, org):
    """One small form per coordinator who verified this person's hours, filled with any earlier rating."""
    given = services.my_ratings(user, org)
    rows = []
    for coordinator in services.coordinators_of(user, org):
        earlier = given.get(coordinator.pk)
        initial = {"coordinator": coordinator.pk}
        if earlier:
            initial |= {"approve": "1" if earlier.approve else "0", "note": earlier.note}
        rows.append((coordinator, RatingForm(initial=initial, auto_id=f"rate-{coordinator.pk}-%s")))
    return rows


@require_http_methods(["GET", "POST"])
@login_required
@never_cache
def write(request, org):
    """Write or change your one review; people without verified hours here read why, and team members cannot review their own nonprofit."""
    org = _nonprofit(org)
    why_not = services.standing_block(request.user, org)
    review = services.own_review(request.user, org)
    form = None
    if why_not is None:
        form = ReviewForm(request.POST or None, initial=_initial(review))
        if request.method == "POST" and form.is_valid():
            try:
                services.save_review(
                    request.user, org, form.cleaned_data["stars"], form.cleaned_data["body"],
                    form.aspects(),
                )  # fmt: skip
            except RuleError as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, _("Your review is saved."))
                return redirect("ratings:reviews", org=org.slug)
    context = {
        "org": org,
        "why_not": why_not,
        "form": form,
        "review": review,
        "rating_forms": _rating_forms(request.user, org) if why_not is None else [],
    }
    return render(request, "ratings/write.html", context)


@require_POST
@login_required
def delete(request, org):
    org = _nonprofit(org)
    if services.delete_review(request.user, org):
        messages.success(request, _("Your review is withdrawn."))
    return redirect("ratings:write", org=org.slug)


@require_POST
@login_required
def rate(request, org):
    """Save a private rating of one coordinator."""
    org = _nonprofit(org)
    form = RatingForm(request.POST)
    try:
        if not form.is_valid():
            raise RuleError(_("Choose whether you approve."))
        data = form.cleaned_data
        services.rate_coordinator(
            request.user, org, data["coordinator"], data["approve"], data["note"]
        )
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request, _("Your rating is saved. Only the nonprofit's leaders can read it.")
        )
    return redirect("ratings:write", org=org.slug)


@require_POST
@login_required
def report(request, org, pk):
    """Report a review for staff to read."""
    org = _nonprofit(org)
    review = get_object_or_404(Review.objects.select_related("org"), pk=pk, org=org)
    form = ReportForm(request.POST)
    try:
        if not form.is_valid():
            raise RuleError(_("Choose a reason."))
        services.report(
            request.user, review, form.cleaned_data["reason"], form.cleaned_data["note"]
        )
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("Thank you. Our team will read your report."))
    return redirect("ratings:reviews", org=org.slug)


@require_safe
@login_required
@never_cache
def mine(request):
    """Endorsements written about you (accept or hide each), and the nonprofits you may review."""
    lists = endorse.of_volunteer(request.user)
    context = {**lists, "reviewable": services.reviewable(request.user)}
    return render(request, "ratings/mine.html", context)


@require_POST
@login_required
def answer(request, pk):
    """Accept an endorsement (it then shows on your public profile) or hide it. Accepting needs the version you read."""
    endorsement = get_object_or_404(Endorsement, pk=pk, volunteer=request.user)
    accept = request.POST.get("action") == "accept"
    try:
        endorse.answer(endorsement, accept, request.POST.get("version", ""))
    except RuleError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            _("It can now show on your public profile, if your profile is public.")
            if accept
            else _("It is hidden. Nobody else sees it."),
        )
    return redirect("ratings:mine")
