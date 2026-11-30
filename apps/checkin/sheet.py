"""The paper sheet of a volunteer day (P3): print it for the table, then type the Start and End times written on it; each line becomes hours verified by the team member who typed them."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_safe

from apps.events import services as days
from apps.events.models import Event
from apps.hours import clock, teamentry
from apps.hours.services import RuleError, may_decide
from apps.levels import printcard
from apps.orgs.access import manage

from . import rotating

BLANK_ROWS = 10
LINES = 10


def _display(user):
    return user.display_name or _("Volunteer")


def _event(org, mine, pk):
    if not days.runs_days(org) or not may_decide(mine.role):
        raise Http404
    return get_object_or_404(Event.objects.select_related("org"), pk=pk, org=org)


@require_safe
@manage
def sheet(request, org, mine, pk):
    """The printable sheet: the day's volunteers by display name, blank rows, Start and End columns, and the day page as a QR code."""
    event = _event(org, mine, pk)
    url = request.build_absolute_uri(f"/opportunities/{event.pk}/")
    names = [
        _display(s.user)
        for s in event.signups.select_related("user").order_by("user__display_name")
    ]
    context = {
        "org": org,
        "event": event,
        "names": names,
        "blank": range(BLANK_ROWS),
        "svg": rotating.svg(url),
        "url": url,
    }
    return render(request, "checkin/sheet.html", context)


def _who(event, text):
    """The person a line names: a card number or print link first, else one sign-up by display name."""
    text = text.strip()
    card, _kind = printcard.card_of(text)
    if card is None:
        card = printcard.card_by_typed_number(text)
    if card is not None:
        return card.user
    found = [
        s.user
        for s in event.signups.select_related("user")
        if _display(s.user).casefold() == text.casefold()
    ]
    if len(found) != 1:
        raise RuleError(
            _("Several volunteers are named “%(name)s”. Type the card number.") % {"name": text}
            if found
            else _("“%(name)s” did not join this day. Type the card number.") % {"name": text}
        )
    return found[0]


def _time(text):
    try:
        return clock.parse(text.strip())
    except (ValueError, AttributeError):
        raise RuleError(_("Type times as hours and minutes, such as 09:30.")) from None


def _line(actor, event, who, start, end):
    volunteer = _who(event, who)
    begin, finish = _time(start), _time(end)
    day = event.starts_at.astimezone(event.tz).date()
    window = clock.window_for(day, begin, finish, event.timezone)
    teamentry.enter(actor, event, volunteer, window, "sheet")
    return _display(volunteer)


def _rows(post):
    return [
        {
            "who": post.get(f"who{i}", ""),
            "start": post.get(f"start{i}", ""),
            "end": post.get(f"end{i}", ""),
        }
        for i in range(LINES)
    ]


@require_http_methods(["GET", "POST"])
@manage
def enter(request, org, mine, pk):
    """Ten lines on one screen, keyboard only. A line with a problem stays, with the reason; the others are saved."""
    event = _event(org, mine, pk)
    rows = [{"who": "", "start": "", "end": ""} for _n in range(LINES)]
    if request.method == "POST":
        posted = _rows(request.POST)
        rows = []
        for row in posted:
            if not any(row.values()):
                rows.append(row)
                continue
            try:
                name = _line(mine, event, row["who"], row["start"], row["end"])
                messages.success(request, _("Saved the hours of %(name)s.") % {"name": name})
                rows.append({"who": "", "start": "", "end": ""})
            except RuleError as error:
                messages.error(request, f"{row['who'] or '—'}: {error}")
                rows.append({**row, "error": True})
        if not any(r.get("error") for r in rows):
            return redirect(request.path)
    return render(request, "checkin/sheet_enter.html", {"org": org, "event": event, "rows": rows})
