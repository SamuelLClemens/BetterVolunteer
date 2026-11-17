"""Who may use quests (slice GM1): a member under 18 sees none of it, and never a share link, until legal items 86 and 145 are answered (the switch minors_enabled in data/quests.json). Today no age is stored and sign-up needs a self-confirmed 18+, so nobody is a minor; is_minor is the one place a later age band (SO1) plugs in."""

from . import config


def is_minor(user):
    """True for a member aged 13 to 17. Nothing records an age yet, so this is False for everyone until SO1 stores an age band."""
    return False


def may_use(user):
    """The quests, passport, rhythm and level-up pages: the master switch, and for a minor also the minors switch."""
    settings = config.settings()
    return settings.enabled and (settings.minors_enabled or not is_minor(user))


def may_share(user):
    """A share card or links on the level-up page: their own switch, and never for a minor."""
    return config.settings().share_enabled and may_use(user) and not is_minor(user)
