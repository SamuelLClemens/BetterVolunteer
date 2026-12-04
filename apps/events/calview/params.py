"""What a visitor asked of the calendar page, read from the address: the view, the date it is anchored on, the chosen date (Month), Mine, and the Find filters; plus every link the page draws (Previous, Next, Today, the views, the filters)."""

import calendar
from datetime import date, timedelta

from django.utils.http import urlencode
from django.utils.translation import gettext

from apps.events import monthgrid
from apps.nearme.find.filters import Find

VIEWS = ("month", "week", "day", "agenda")
AGENDA_DAYS = 30  # one Agenda page
KEYS = {"month": "m", "week": "w", "day": "d", "agenda": "a"}  # the keyboard letters


def _last_of(month):
    return date(month[0], month[1], calendar.monthrange(*month)[1])


def _plus_months(day, step):
    year, month = monthgrid.shift((day.year, day.month), step)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


class Params:
    """One request: its market, view, anchor date and filters. `anchor` is always inside the months the calendar opens (`outside` says it was not)."""

    def __init__(self, request, market, today):
        get = request.GET
        self.market, self.today = market, today
        self.find = Find(get, market)
        self.view = get.get("view") if get.get("view") in VIEWS else "month"
        self.mine = get.get("mine") == "1" and request.user.is_authenticated
        first, last = monthgrid.allowed(today)
        self.floor, self.ceiling = date(*first, 1), _last_of(last)
        month = monthgrid.parse_month(get.get("month", ""))
        asked = monthgrid.parse_day(get.get("date", "")) or monthgrid.parse_day(get.get("day", ""))
        if asked is None and month:
            asked = today if (today.year, today.month) == month else date(*month, 1)
        asked = asked or today
        self.anchor = min(max(asked, self.floor), self.ceiling)
        self.outside = self.anchor != asked
        chosen = monthgrid.parse_day(get.get("day", ""))
        self.selected = chosen if chosen and self.view == "month" and not self.outside else None

    # the range of dates the view draws
    @property
    def start(self):
        if self.view == "month":
            return monthgrid.weeks((self.anchor.year, self.anchor.month), market=self.market)[0][0]
        if self.view == "week":
            back = (self.anchor.weekday() - monthgrid.first_weekday(market=self.market)) % 7
            return self.anchor - timedelta(days=back)
        return self.anchor

    @property
    def end(self):
        if self.view == "month":
            return monthgrid.weeks((self.anchor.year, self.anchor.month), market=self.market)[-1][
                -1
            ]
        span = {"week": 7, "day": 1, "agenda": AGENDA_DAYS}[self.view]
        return self.start + timedelta(days=span - 1)

    def step(self, direction):
        """The anchor one Previous (-1) or Next (1) away, or None when that is outside the months the calendar opens."""
        if self.view == "month":
            target = _plus_months(self.anchor.replace(day=1), direction)
        else:
            days = {"week": 7, "day": 1, "agenda": AGENDA_DAYS}[self.view]
            target = self.anchor + timedelta(days=direction * days)
        return target if self.floor <= target <= self.ceiling else None

    # links
    def link(self, view=None, day=None, select=None, mine=None, filters=None, anchor=True):
        """The address of this page with parts changed. `filters` is a dict of filter values (None for the current ones); `select` is the Month's chosen date."""
        view = view or self.view
        got = {"view": view}
        if day and anchor:
            got["date"] = day.isoformat()
        if select:
            got["day"] = select.isoformat()
        if self.mine if mine is None else mine:
            got["mine"] = "1"
        got.update(self.find.values() if filters is None else filters)
        return "?" + urlencode(got, doseq=True)

    @property
    def all_link(self):
        return self.link(mine=False)

    @property
    def mine_link(self):
        return self.link(mine=True)

    @property
    def clear_link(self):
        return self.link(filters={})

    def without(self, *names):
        """The filters in use, minus these names."""
        return {k: v for k, v in self.find.values().items() if k not in names}

    def nav(self):
        """Today, Previous and Next (each None when outside the months the calendar opens) and the words that name them."""
        names = {
            "month": (gettext("Previous month"), gettext("Next month")),
            "week": (gettext("Previous week"), gettext("Next week")),
            "day": (gettext("Previous day"), gettext("Next day")),
            "agenda": (gettext("Previous 30 days"), gettext("Next 30 days")),
        }[self.view]
        out = []
        for direction, name in zip((-1, 1), names, strict=True):
            target = self.step(direction)
            out.append((self.link(day=target) if target else None, name))
        return {
            "today": self.link(day=self.today),
            "previous": out[0],
            "next": out[1],
        }

    def views(self):
        """[(view, label, address, key, current)] for the switcher."""
        labels = {
            "month": gettext("Month"),
            "week": gettext("Week"),
            "day": gettext("Day"),
            "agenda": gettext("Agenda"),
        }
        return [
            (v, labels[v], self.link(view=v, day=self.anchor), KEYS[v], v == self.view)
            for v in VIEWS
        ]

    @property
    def hidden_pairs(self):
        """The form that picks causes keeps everything else."""
        return self.hidden("cause")

    def hidden(self, *skip):
        """(name, value) pairs for a form that keeps the view, the date, Mine and the filters not named in `skip`."""
        pairs = [("view", self.view), ("date", self.anchor.isoformat())]
        if self.mine:
            pairs.append(("mine", "1"))
        for name, value in self.find.values().items():
            if name not in skip:
                pairs += [(name, one) for one in ([value] if isinstance(value, str) else value)]
        return pairs
