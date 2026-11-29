"""Who may use which part of the journal (JR1): a signed-in member, while the part's switch is on, and never a minor until item 150 (b) (and 86) is answered. The check "is this member under 18?" is `apps.quests.minors.is_minor`, called through the module so a test can switch it on; no age is stored today, so it says no for everyone. Each answer tests the switch first, so a part that is off costs no query."""

from apps.media import services as media
from apps.quests import minors

from . import config


def _adult_or_allowed(user):
    return bool(
        user is not None
        and user.is_authenticated
        and (config.minors_enabled() or not minors.is_minor(user))
    )


def may_journal(user):
    """Write, edit, delete and read one's own entries."""
    return bool(config.journal_enabled() and _adult_or_allowed(user))


def may_photos(user):
    """Add photos to an entry: the photos switch, the journal, and a configured private image storage."""
    return bool(config.photos_enabled() and media.enabled() and may_journal(user))


def may_share(user):
    """Choose an audience wider than Only me."""
    return bool(config.sharing_enabled() and may_journal(user))


def may_year_ago(user):
    return bool(config.year_ago_enabled() and may_journal(user))


def same_class(first, second):
    """True when both are adults or both are minors: nothing passes between an adult and a minor."""
    return minors.is_minor(first) == minors.is_minor(second)
