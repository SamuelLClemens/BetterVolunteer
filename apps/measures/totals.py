"""The totals of the Impact and Donate page (DN1) for one country, as whole numbers, read through the same functions as the staff measures (hours.py, people.py): the verified hours (the north star's count over every month, and over the last full month alone), the nonprofits and active members of the staff page, and the pledged businesses. Days done and benefits have no staff measure yet; they are counted here from the stored rows. The floor of ten is applied by impact.py, never here."""

from dataclasses import dataclass, replace
from datetime import date, timedelta

from apps.benefits.models import Reservation

from . import hours, people, windows

EPOCH = date(2000, 1, 1)  # before any hour could be logged
GIVEN = ("claimed", "redeemed")  # a unit a member took
DONATED = ("donated", "passed", "lapsed")  # a unit a member gave to the Community Pool


@dataclass(frozen=True)
class Totals:
    minutes: int  # verified minutes, all time
    month_minutes: (
        int  # verified minutes of the last full calendar month: the staff north star, summed
    )
    days: int  # published days with at least one verified entry
    nonprofits: int  # approved nonprofits now
    members: int  # Active members now
    businesses: int  # pledged businesses now
    given: int  # benefit units members claimed or used
    donated: int  # benefit units members gave to the Community Pool


def _sum(counter):
    """A staff figure keyed by metro, added up over every key: a place outside every launch metro counts here too."""
    return sum(counter.values())


def for_country(country, win=None):
    """Every total of one country, never of two together."""
    win = win or windows.current()
    everything = replace(win, month_start=EPOCH, month_end=win.today + timedelta(days=1))
    return Totals(
        minutes=_sum(hours.north_star(country, everything)),
        month_minutes=_sum(hours.north_star(country, win)),
        days=hours._verified(country, event__isnull=False).values("event_id").distinct().count(),
        nonprofits=_sum(people.claimed_nonprofits(country)),
        members=_sum(people.active_members(country, win)),
        businesses=_sum(people.pledged_businesses(country)),
        given=Reservation.objects.filter(offer__business__country=country, state__in=GIVEN).count(),
        donated=Reservation.objects.filter(
            offer__business__country=country, state__in=DONATED
        ).count(),
    )
