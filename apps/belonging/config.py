"""The switches and numbers of recaps, kudos, day chat, follows and the calm list (slice SO2), read once from data/belonging.json (DRAFT; legal items 208 to 217, owner questions 218 to 222). A file that cannot be read keeps every switch off."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "belonging.json"
DEFAULTS = {
    "recaps_enabled": False,
    "kudos_enabled": False,
    "chat_enabled": False,
    "follows_enabled": False,
    "going_enabled": False,
    "calm_enabled": False,
    "minors_enabled": False,
    "recap_window_minutes": 120,
    "recap_next_days": 3,
    "outcome_label_max_chars": 60,
    "outcome_count_max": 1_000_000,
    "kudos_kinds": [],
    "chat_opens_hours_before": 48,
    "chat_read_only_hours_after": 72,
    "chat_message_max_chars": 500,
    "chat_max_per_hour": 20,
    "chat_show_last": 100,
    "chat_links_allowed": False,
    "chat_keep_days": 30,
    "chat_reasons": [],
    "calm_days": 14,
    "calm_max_items": 60,
}


@cache
def _data():
    try:
        return {**DEFAULTS, **json.loads(SOURCE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def recaps_enabled():
    """Switch 1 (OFF): the recap made at check-out, the team's number for a day and sharing a recap."""
    return _data().get("recaps_enabled") is True


def kudos_enabled():
    """Switch 2 (OFF): one-tap kudos from a fixed list between people who met on a day."""
    return _data().get("kudos_enabled") is True


def chat_enabled():
    """Switch 3 (OFF): the chat of a day, for the people signed up for it, around the day only."""
    return _data().get("chat_enabled") is True


def follows_enabled():
    """Switch 4 (OFF): following a nonprofit."""
    return _data().get("follows_enabled") is True


def going_enabled():
    """Switch 5 (OFF): a member may let their connections see which days they are going to."""
    return _data().get("going_enabled") is True


def calm_enabled():
    """Switch 6 (OFF): the calm list of recaps and news from connections and followed nonprofits."""
    return _data().get("calm_enabled") is True


def minors_enabled():
    """OFF (item 208): a member under 18 uses nothing here. No age is stored today, so nobody is a minor yet."""
    return _data().get("minors_enabled") is True


def any_enabled():
    """True when any switch is on: the only time a day's page draws any part of this slice."""
    return any(
        (
            recaps_enabled(),
            kudos_enabled(),
            chat_enabled(),
            follows_enabled(),
            going_enabled(),
            calm_enabled(),
        )
    )


def recap_window():
    """Minutes after a check-out in which saving it still makes a recap (120)."""
    return _data()["recap_window_minutes"]


def recap_next_days():
    """How many days a recap suggests next."""
    return _data()["recap_next_days"]


def outcome_label_max():
    return _data()["outcome_label_max_chars"]


def outcome_count_max():
    return _data()["outcome_count_max"]


def kudos_kinds():
    """The fixed positive list, as (slug, label in the active language): there is no free text."""
    return [(row["slug"], gettext(row["label"])) for row in _data()["kudos_kinds"]]


def kudos_label(slug):
    """The words of one kind of kudos, or an empty string for a slug that is no longer on the list."""
    return dict(kudos_kinds()).get(slug, "")


def opens_hours_before():
    """Posting in a day's chat opens this many hours before the day starts (48)."""
    return _data()["chat_opens_hours_before"]


def read_only_hours_after():
    """The chat stays readable this many hours after the day ends (72), then it closes."""
    return _data()["chat_read_only_hours_after"]


def message_max():
    return _data()["chat_message_max_chars"]


def max_per_hour():
    """The most messages one person posts in one day's chat in an hour."""
    return _data()["chat_max_per_hour"]


def show_last():
    """How many of the newest messages a chat page shows."""
    return _data()["chat_show_last"]


def links_allowed():
    return _data().get("chat_links_allowed") is True


def keep_days():
    """Days after a chat closes that its messages are deleted (30)."""
    return _data()["chat_keep_days"]


def reasons():
    """The reasons for a report of a chat message, as (slug, label in the active language)."""
    return [(row["slug"], gettext(row["label"])) for row in _data()["chat_reasons"]]


def calm_days():
    return _data()["calm_days"]


def calm_max():
    return _data()["calm_max_items"]
