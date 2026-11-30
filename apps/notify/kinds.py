"""The registry of notice kinds: what each is called, how its text is written from the stored facts, and where it leads. A later slice adds a kind by registering one here, with no schema change."""

from collections import namedtuple
from collections.abc import Callable
from dataclasses import dataclass

# Stored on every notice of that kind (`Notice.kind`), so a slug never changes. The hours rules import these, never `builtin.py`.
HOURS_DECIDED = "hours_decided"
CORRECTION_DECIDED = "correction_decided"
NOTES_SENT = "notes_sent"
DAY_MESSAGE = "day_message"
DAY_REMINDER = "day_reminder"
DAYS_OPEN = "days_open"
ENDORSEMENT_OFFERED = "endorsement_offered"
ROLE_UPDATE = "role_update"
ROLE_SKILL = "role_skill"
FIND_DIGEST = "find_digest"
MESSAGE_RECEIVED = "message_received"
CONNECTION_ASKED = "connection_asked"
RECORD_ABOUT_YOU = "record_about_you"
APPEAL_DECIDED = "appeal_decided"
CREW_DAY_HELD = "crew_day_held"
HOLD_LAPSED = "hold_lapsed"
BUDDY_JOINED = "buddy_joined"
RECAP_READY = "recap_ready"
SOCIAL_INVITE = "social_invite"

# `link` is (URL name, keyword arguments): the page the notice is about, built when the notice is shown.
# `stop` (optional, same shape) is a one-click page that ends what sends this kind (a saved search); the email then carries it
# in the body and as the List-Unsubscribe header.
Written = namedtuple("Written", "title body link stop", defaults=(None,))


@dataclass(frozen=True)
class Kind:
    slug: str  # stored on every notice, so it never changes
    label: str  # the name on the preferences page (lazy, translated)
    about: str  # one line there saying when it is sent
    write: Callable[[dict], Written]  # facts in, words out (translated into the active language)
    email: bool = True  # False: in-app only, with no email choice to offer


_kinds = {}


def register(kind):
    """Add a kind. Registering the same slug twice is a mistake."""
    if kind.slug in _kinds:
        raise ValueError(f"notice kind {kind.slug!r} is already registered")
    _kinds[kind.slug] = kind
    return kind


def get(slug):
    """The kind, or None for a notice whose kind no longer exists (its row stays; it is listed without words)."""
    return _kinds.get(slug)


def emailing():
    """The kinds a member can switch email on or off for, in the order they were registered."""
    return [kind for kind in _kinds.values() if kind.email]
