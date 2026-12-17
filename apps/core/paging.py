"""Plain-link paging for a list of cards (BV-REW2): a page number from the query string, the slice for that page and the Previous and Next addresses. No JavaScript, every item stays reachable."""

from dataclasses import dataclass
from urllib.parse import urlencode


@dataclass(frozen=True)
class Pager:
    items: tuple  # the entries of this page
    page: int  # 1-based, clamped to the pages that exist
    pages: int
    total: int
    previous: str  # address of the page before, "" on the first
    next: str  # address of the page after, "" on the last

    @property
    def paged(self):
        return self.pages > 1


def clean_page(value):
    """The page number from the query string; anything that is not a positive whole number is page 1."""
    value = str(value or "").strip()
    if not (value.isascii() and value.isdecimal() and len(value) <= 6):  # no "²", no 5,000 digits
        return 1
    return int(value) if 0 < int(value) < 10**6 else 1


def page_of(index, per):
    """The page that holds the item at this 0-based position."""
    return index // per + 1


def paginate(items, raw_page, per, params=None, fragment=""):
    """Slice `items` for the page asked for. `params` are the other query values to keep in the links (the page is added), `fragment` is the id the links jump to."""
    if not hasattr(
        items, "model"
    ):  # a queryset is counted and cut by the database, anything else is held
        items = tuple(items)
    total = items.count() if hasattr(items, "model") else len(items)
    pages = max(1, -(-total // per))
    page = min(clean_page(raw_page), pages)

    def link(number):
        query = {key: value for key, value in (params or {}).items() if value}
        query["page"] = number  # page 1 too: the address itself says a page was asked for
        tail = f"#{fragment}" if fragment else ""
        return f"?{urlencode(query)}{tail}"

    return Pager(
        tuple(items[(page - 1) * per : page * per]),
        page,
        pages,
        total,
        link(page - 1) if page > 1 else "",
        link(page + 1) if page < pages else "",
    )
