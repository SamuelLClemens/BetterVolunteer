"""Who may use quests (slice GM1): a member under 18 sees none of it, and never a share link, until legal items 86 and 145 are answered (the switch minors_enabled in data/quests.json). Sign-up asks a date of birth (BVA-16) and admits under 18 only while the switch in data/age.json is ON (OFF), so today nobody is a minor; is_minor reads that date through apps/accounts/age.py."""

from apps.accounts import age

from . import config


def is_minor(user):
    """True for a member whose stored date of birth (BVA-16) makes them under 18. Accounts with no date are adults by their 18+ tick; the date can be under 18 only while `teens_enabled` in data/age.json is ON."""
    return age.is_minor(user)


def may_use(user):
    """The quests, passport, rhythm and level-up pages: the master switch, and for a minor also the minors switch."""
    settings = config.settings()
    return settings.enabled and (settings.minors_enabled or not is_minor(user))


def may_share(user):
    """A share card or links on the level-up page: their own switch, and never for a minor."""
    return config.settings().share_enabled and may_use(user) and not is_minor(user)
