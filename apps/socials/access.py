"""Who may use after-good socials (slice SO3): a signed-in member while the switch is on, and never a minor until item 362 (and 86) is answered. The check "is this member under 18?" is `apps.quests.minors.is_minor`, called through the module so a test can switch it on; no age is stored today, so it says no for everyone. Each answer tests the switch first, so a part that is off costs no query."""

from apps.quests import minors

from . import config


def may_see(user):
    """A signed-in member, adult unless `minors_enabled` (item 362)."""
    return bool(
        config.socials_enabled()
        and user is not None
        and user.is_authenticated
        and (config.minors_enabled() or not minors.is_minor(user))
    )


def may_see_perk(user):
    """The business's one line is drawn only while the Sponsored switch is on, and never to a minor or an ad-free member."""
    if not (config.sponsored_enabled() and may_see(user)):
        return False
    from apps.sponsors import adfree  # imported late: sponsors builds on many apps

    return not (minors.is_minor(user) or adfree.is_ad_free(user))


def is_minor(user):
    return minors.is_minor(user)
