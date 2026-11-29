"""Small response helper of the journal (JR1): every page of it is kept out of search results."""


def noindex(response):
    """A journal page is never indexed."""
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
