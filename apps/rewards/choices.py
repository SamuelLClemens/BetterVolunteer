"""A member's saved choices for their benefits (owner's request of 2026-11-02): one switch, "Donate my benefits" (off until they turn it on), and for each level they have unlocked Claim or Donate. While the Community Pool is on (G6) the daily run honours them: a unit it would hold for a member whose choice for their level is Donate (their own pick, else the switch) is donated at once (`apps/benefits/pool.py`); with it off they are wishes only. A choice is never deleted when the level is lost, and "Download my data" lists it."""

from apps.accounts import services as accounts
from apps.levels.ladder import get

from .models import BenefitChoice, DonateSetting

CHOICES = (BenefitChoice.CLAIM, BenefitChoice.DONATE)


class Refused(ValueError):
    """The choice was not saved: an unknown level or answer, or a level the member has not reached."""


def switch_is_on(user):
    return DonateSetting.objects.filter(user=user, donate_all=True).exists()


def set_switch(user, on):
    """Turn Donate my benefits on or off; the explicit choices per level stay as they are."""
    DonateSetting.objects.update_or_create(user=user, defaults={"donate_all": bool(on)})


def saved(user):
    """The member's explicit choices as {level number: "claim" or "donate"}."""
    return dict(BenefitChoice.objects.filter(user=user).values_list("level", "choice"))


def choose(user, number, choice, minutes):
    """Save Claim or Donate for one level; the member's verified minutes must reach that level."""
    level = get(number)
    if level is None or choice not in CHOICES:
        raise Refused("unknown level or choice")
    if minutes < level.minutes:
        raise Refused("level not reached")
    BenefitChoice.objects.update_or_create(
        user=user, level=level.number, defaults={"choice": choice}
    )


def effective(picks, switch, number):
    """(choice, by_switch): the member's own pick, else donate while the switch is on, else nothing yet."""
    if number in picks:
        return picks[number], False
    return (BenefitChoice.DONATE, True) if switch else ("", False)


@accounts.exporter("benefit_choices")
def export(user):
    """Part of "Download my data": the Donate my benefits switch and the Claim or Donate choice for each level."""
    setting = DonateSetting.objects.filter(user=user).first()
    picks = saved(user)
    if setting is None and not picks:
        return None
    rows = []
    for number, choice in sorted(picks.items()):
        level = get(number)
        rows.append({"level": number, "fruit": level.fruit if level else "", "choice": choice})
    return {"donate_my_benefits": bool(setting and setting.donate_all), "levels": rows}
