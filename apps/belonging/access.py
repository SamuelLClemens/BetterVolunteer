"""Who may use which part of this slice (SO2): a signed-in member, while the part's switch is on, and never a minor until item 208 (and 86) is answered. The check "is this member under 18?" is `apps.quests.minors.is_minor`, called through the module so a test can switch it on; no age is stored today, so it says no for everyone. Each answer tests the switch first, so a part that is off costs no query."""

from apps.quests import minors

from . import config


def _adult_or_allowed(user):
    return bool(
        user is not None
        and user.is_authenticated
        and (config.minors_enabled() or not minors.is_minor(user))
    )


def may_recap(user):
    return bool(config.recaps_enabled() and _adult_or_allowed(user))


def may_kudos(user):
    return bool(config.kudos_enabled() and _adult_or_allowed(user))


def may_chat(user):
    return bool(config.chat_enabled() and _adult_or_allowed(user))


def may_follow(user):
    return bool(config.follows_enabled() and _adult_or_allowed(user))


def may_going(user):
    return bool(config.going_enabled() and _adult_or_allowed(user))


def may_calm(user):
    return bool(config.calm_enabled() and _adult_or_allowed(user))


def same_class(first, second):
    """True when both are adults or both are minors: nothing passes between an adult and a minor (messages, kudos, names)."""
    return minors.is_minor(first) == minors.is_minor(second)
