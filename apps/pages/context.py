"""Template context from the public pages: whether the page of other opportunities exists yet (R1a), so the Volunteers door and an empty Explore page link to it only once it is open, and which of the pages that wait for sign-off (L6b) are open, so the footer links to each only then."""

from . import elsewhere, public


def other_opportunities(request):
    return {"other_opportunities_open": elsewhere.is_open()}


def open_pages(request):
    return {"open_pages": public.open_pages()}
