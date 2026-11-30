"""The estimated value of a member's verified time (slice C10b): whole verified hours times the published rate of the member's market (data/profile_share.json, US only today), shown as an estimate with its source and year named. Built only while the switch is on, never for a minor, never for a market with no rate; `services.build` makes it from the Contributions figures, so it is hidden wherever they are."""

from dataclasses import dataclass

from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core import markets
from apps.quests import minors

from . import shareconfig

# The words in data/profile_share.json, marked here so `i18n.py extract` finds them (a test keeps the two lists equal).
WORDING = (
    _("Estimated value of time"),
    _(
        "Verified hours times %(rate)s, the %(source)s estimate of the value of one volunteer hour for %(year)s. An estimate, not a payment, a donation or a tax figure."
    ),
    _("The %(year)s figure is preliminary."),
)


@dataclass(frozen=True)
class Estimate:
    """What the Contributions part prints: the figure, its label and the sentence that says what it is."""

    figure: str
    label: str
    note: str


def market_of(user):
    """The member's market (IL or US) from where they joined, else this deploy's; the same notion the credentials use."""
    code = (getattr(user, "country", "") or "").upper()
    return code if code in markets.MARKETS else markets.default_market()


def estimate(user, stats):
    """The Estimate for these verified figures, or None: switch off, a minor, no hours, or a market with no rate."""
    if not shareconfig.value_enabled() or stats is None or minors.is_minor(user):
        return None
    rate = shareconfig.rate_for(market_of(user))
    if rate is None or not stats.hours:
        return None
    given = {"rate": f"{rate.symbol}{rate.amount}", "source": rate.source, "year": rate.year}
    note = gettext(rate.note) % given
    if rate.preliminary:
        note = f"{note} {gettext(rate.preliminary_note) % given}"
    return Estimate(f"{rate.symbol}{int(rate.amount * stats.hours):,}", gettext(rate.label), note)
