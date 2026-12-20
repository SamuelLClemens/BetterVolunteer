"""Search the open volunteer days: words, cause, city, date window and places left; the list and the map show the same result."""

from dataclasses import dataclass
from datetime import timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.orgs.enrich import cardlogo

from . import causes, services

MAX_SCAN = 500  # open days looked at per search: far more than a pilot posts
MAX_SHOWN = 100  # days listed (and pinned) at once; a longer result asks people to narrow it
MAX_WORDS = 5
WINDOWS = {"today": 0, "week": 6, "month": 29}  # last day of the window, counted from today


class SearchForm(forms.Form):
    """The filters, read from the query string; a value that is not on offer is ignored."""

    q = forms.CharField(
        label=_("Search"),
        required=False,
        max_length=80,
        widget=forms.TextInput(attrs={"type": "search", "autocomplete": "off"}),
    )
    cause = forms.ChoiceField(label=_("Cause"), required=False)
    place = forms.ChoiceField(label=_("City"), required=False)
    when = forms.ChoiceField(
        label=_("When"),
        required=False,
        choices=[
            ("", _("Any date")),
            ("today", _("Today")),
            ("week", _("Next 7 days")),
            ("month", _("Next 30 days")),
        ],
    )
    spots = forms.BooleanField(label=_("Only days with places left"), required=False)

    def __init__(self, data, cities):
        super().__init__(data)
        self.fields["cause"].choices = [("", _("Any cause")), *causes.choices()]
        self.fields["place"].choices = [("", _("Any city")), *((city, city) for city in cities)]


@dataclass
class Search:
    form: SearchForm
    days: list  # at most MAX_SHOWN, soonest first
    total: int  # days that match, before the cap
    known: int  # open days of any kind: 0 means nothing is listed at all

    @property
    def active(self):
        return any(self.form.cleaned_data.values())

    @property
    def capped(self):
        return self.total > len(self.days)


def _words(event):
    """Everything a person might type to find this day, in one lowercase string."""
    labels = (str(causes.label(slug)) for slug in event.cause_slugs)
    parts = (
        event.title,
        event.description,
        event.org.name,
        event.venue_name,
        ""
        if event.private_site
        else event.address,  # a private address cannot be found by typing it (OP1)
        event.city,
        *labels,
    )
    return " ".join(parts).casefold()


def _starts_within(event, last_day):
    """True when the day starts by the end of the window, counted on the venue's own calendar."""
    today = timezone.now().astimezone(event.tz).date()
    return event.local_start.date() <= today + timedelta(days=last_day)


def _matches(event, data):
    words = data.get("q", "").casefold().split()[:MAX_WORDS]
    if words:
        text = _words(event)
        if not all(word in text for word in words):
            return False
    if data.get("cause") and data["cause"] not in event.cause_slugs:
        return False
    if data.get("place") and event.city.casefold() != data["place"].casefold():
        return False
    if data.get("when") and not _starts_within(event, WINDOWS[data["when"]]):
        return False
    return not (data.get("spots") and event.is_full)


def run(params, country=None):
    """Filter the open days by the query string, in one market's country when it is given (slice L5a). Done in Python so words match in every script
    (SQLite folds case for English only) and "today" follows each venue's clock, not the server's."""
    days = services.upcoming().filter(status="published")
    if country:
        days = days.filter(country=country)
    rows = list(days[:MAX_SCAN])
    cities = sorted({row.city for row in rows if row.city}, key=str.casefold)
    form = SearchForm(params, cities)
    form.is_valid()  # a bad value drops out of cleaned_data; the page never shows a filter error
    found = [row for row in rows if _matches(row, form.cleaned_data)]
    shown = found[:MAX_SHOWN]
    cardlogo.attach(shown)
    return Search(form=form, days=shown, total=len(found), known=len(rows))
