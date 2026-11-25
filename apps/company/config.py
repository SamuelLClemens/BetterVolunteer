"""The company volunteering switches and numbers, read once from data/company.json (DRAFT; legal items 90, 152 and 174 to 178). A file that cannot be read keeps every part off."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

logger = logging.getLogger(__name__)
SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "company.json"


@dataclass(frozen=True)
class Settings:
    join_enabled: bool = False  # a colleague may join a business's team by work email (item 174)
    team_enabled: bool = (
        False  # the team reads counts, challenges, paid time and the CSV (items 90, 175)
    )
    public_enabled: bool = (
        False  # the business page shows its team's volunteering as counts (item 176)
    )
    team_days_enabled: bool = (
        False  # a business proposes a team day, a nonprofit answers (item 177)
    )
    grants_enabled: bool = (
        False  # the volunteer grant pledge shows and totals reach the report (152, 178)
    )
    window_days: int = 365  # how far back the counts look
    max_domains: int = 3  # work domains one business may claim
    join_tries_per_day: int = 5  # links one member may ask for in a day
    address_tries_per_day: int = 3  # links sent to one address in a day
    link_valid_hours: int = 24  # how long an emailed link works
    vto_max_hours: int = 80  # the most paid volunteer hours a year a business may state
    live_challenges: int = 3  # challenges one business may run at once
    team_day_max_expected: int = 200  # the most colleagues one team day may ask for
    open_team_days: int = 10  # proposals one business may leave waiting for an answer
    grant_max_per_hour: int = 50000  # the most one hour may be pledged, in the smallest unit
    refused_domains: tuple = ()  # never claimable: public email providers, shared suffixes, example names

    @property
    def any_on(self):
        """True while at least one part is on: the pages of the feature answer 404 otherwise."""
        return any(
            (
                self.join_enabled,
                self.team_enabled,
                self.public_enabled,
                self.team_days_enabled,
                self.grants_enabled,
            )
        )


def _whole(value, key, low=1, high=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise ValueError(f"{key} must be a whole number of {low} or more")
    if high is not None and value > high:
        raise ValueError(f"{key} must be at most {high}")
    return value


def _names(rows):
    names = []
    for row in rows:
        if not isinstance(row, str) or not row.strip():
            raise ValueError("refused_domains must be a list of domain names")
        names.append(row.strip().lower())
    return tuple(names)


@cache
def settings():
    try:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
        return Settings(
            join_enabled=data["join_enabled"] is True,
            team_enabled=data["team_enabled"] is True,
            public_enabled=data["public_enabled"] is True,
            team_days_enabled=data["team_days_enabled"] is True,
            grants_enabled=data["grants_enabled"] is True,
            window_days=_whole(data["window_days"], "window_days", 7, 730),
            max_domains=_whole(data["max_domains"], "max_domains", 1, 10),
            join_tries_per_day=_whole(data["join_tries_per_day"], "join_tries_per_day"),
            address_tries_per_day=_whole(data["address_tries_per_day"], "address_tries_per_day"),
            link_valid_hours=_whole(data["link_valid_hours"], "link_valid_hours", 1, 168),
            vto_max_hours=_whole(data["vto_max_hours"], "vto_max_hours", 1, 400),
            live_challenges=_whole(data["live_challenges"], "live_challenges", 1, 20),
            team_day_max_expected=_whole(data["team_day_max_expected"], "team_day_max_expected"),
            open_team_days=_whole(data["open_team_days"], "open_team_days"),
            grant_max_per_hour=_whole(data["grant_max_per_hour"], "grant_max_per_hour"),
            refused_domains=_names(data["refused_domains"]),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning(
            "data/company.json cannot be read: company volunteering stays off", exc_info=True
        )
        return Settings()
