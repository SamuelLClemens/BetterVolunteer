"""Template context from the public pages: whether the page of other opportunities exists yet (R1a), so the Volunteers door and an empty Explore page link to it only once it is open."""

from . import elsewhere


def other_opportunities(request):
    return {"other_opportunities_open": elsewhere.is_open()}
