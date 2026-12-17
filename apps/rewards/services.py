"""Rewards rules: the base discount belongs to Active members (8 verified hours in the last 365 days) and a tier is unlocked when the member's verified hours reach its level (both read from apps.levels, never stored); the next tier to unlock and the hours still to go are worked out for each reader, together with what the member chose to do with each benefit (choices.py)."""

from dataclasses import dataclass

from apps.core import paging
from apps.levels import services as levels

from . import choices
from .catalog import Base, Tier, all_tiers, base

FILTERS = ("all", "unlocked", "locked")  # the ?show= values; anything else shows all
SOON = 3  # the next levels shown first, in the open
PER_PAGE = 4  # unlocked benefits on one page, newest first (BV-REW2)


@dataclass(frozen=True)
class Reward:
    """One benefit tier as one member sees it."""

    tier: Tier
    state: str  # "unlocked", "next" (the first tier still locked) or "locked"
    minutes_to_go: int  # verified minutes still needed; 0 once unlocked
    percent: int  # how far the member is from the previous tier's hours to this one's
    choice: str = ""  # "claim", "donate" or "" (nothing chosen yet)
    by_switch: bool = False  # the choice is Donate only because the member's switch is on

    @property
    def level(self):
        return self.tier.level

    @property
    def locked(self):
        return self.state != "unlocked"


@dataclass(frozen=True)
class Overview:
    """What the Rewards page shows one member."""

    standing: levels.Standing  # level, verified minutes and the way to the next fruit level
    show: str  # the active filter, one of FILTERS
    rewards: tuple[Reward, ...]  # the tiers the filter lets through, lowest level first
    counts: dict[str, int]  # how many tiers each filter shows
    upcoming: Reward | None  # the next tier to unlock; None once every tier is unlocked
    membership: levels.Membership  # Active or not: the base discount is for Active members
    base: Base  # the flat discount for them
    donating: bool  # the Donate my benefits switch
    pager: paging.Pager  # the unlocked benefits, newest first, for the page asked for
    open_unlocked: bool = False  # the fold of unlocked benefits starts open: a page, or the Unlocked filter, was asked for

    @property
    def soon(self):
        """The next three benefits still to unlock, shown first (the next one, then two locked)."""
        return tuple(reward for reward in self.rewards if reward.locked)[:SOON]

    @property
    def folded(self):
        """The locked benefits after those three: the page folds them behind one control."""
        return tuple(reward for reward in self.rewards if reward.locked)[SOON:]

    @property
    def unlocked(self):
        """Every unlocked benefit on the page asked for, newest first."""
        return self.pager.items

    def page_for(self, level):
        """The page of unlocked benefits that holds this level (its card keeps its place after a choice is saved)."""
        order = [r.level.number for r in reversed(self.rewards) if not r.locked]
        return paging.page_of(order.index(level), PER_PAGE) if level in order else 1


def rewards_for(minutes, picks=None, switch=False):
    """Every tier for a member with this many verified minutes, lowest level first. A choice is shown only on an unlocked tier."""
    rewards, floor, upcoming_found = [], 0, False
    for tier in all_tiers():
        needed = tier.level.minutes
        if minutes >= needed:
            choice, by_switch = choices.effective(picks or {}, switch, tier.level.number)
            rewards.append(Reward(tier, "unlocked", 0, 100, choice, by_switch))
        elif not upcoming_found:
            percent = 100 * (minutes - floor) // (needed - floor)
            rewards.append(Reward(tier, "next", needed - minutes, percent))
            upcoming_found = True
        else:
            rewards.append(Reward(tier, "locked", needed - minutes, 0))
        floor = needed
    return rewards


def clean_filter(value):
    """The filter from the query string; anything unknown shows every tier."""
    return value if value in FILTERS else "all"


def overview(user, show="all", page=None):
    """The member's own rewards: one read of their verified hours, then everything is worked out here."""
    standing, membership = levels.read(user)
    switch = choices.switch_is_on(user)
    everything = rewards_for(standing.minutes, choices.saved(user), switch)
    show = clean_filter(show)
    unlocked = [reward for reward in everything if not reward.locked]
    shown = {"all": everything, "unlocked": unlocked}.get(
        show, [reward for reward in everything if reward.locked]
    )
    counts = {
        "all": len(everything),
        "unlocked": len(unlocked),
        "locked": len(everything) - len(unlocked),
    }
    upcoming = next((reward for reward in everything if reward.state == "next"), None)
    pager = paging.paginate(
        reversed([reward for reward in shown if not reward.locked]),
        page,
        PER_PAGE,
        {"show": show if show != "all" else ""},
        "unlocked",
    )
    return Overview(
        standing,
        show,
        tuple(shown),
        counts,
        upcoming,
        membership,
        base(),
        switch,
        pager,
        bool(page) or show == "unlocked",
    )
