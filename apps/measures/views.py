"""The staff measures page (ME1) and the public Impact and Donate page (DN1): the north star and the section 13 measures for each launch metro, counted from stored rows. Staff only: anyone else, and staff too while data/measures.json has the page off, gets the same 404 that a page which does not exist gets."""

from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.core import markets

from . import config, services
from .impact import page as impact_page


@require_safe
@never_cache
def staff(request):
    if not request.user.is_staff or not config.enabled():
        raise Http404
    response = render(request, "measures/staff.html", services.page())
    response["X-Robots-Tag"] = "noindex"
    return response


@require_safe
def impact(request):
    """The public Impact and Donate page (DN1): the totals of the visitor's own country, with no number under ten."""
    return render(request, "measures/impact.html", impact_page(markets.of(request)))
