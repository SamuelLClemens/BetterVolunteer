"""The gate of a money donation (BZ8b scaffold; rule 7 of the BZ plan). The Pay controls exist only while every layer is open: the switch here, `money_donations_open`, `donate_enabled` and a registered provider. Nothing in this file opens any of them."""

from apps.core import launch
from apps.measures import impact_config
from apps.sponsors import payments

from . import config


def closed_reasons(wallet=False):
    """What still keeps the gate shut, one short word each; an empty list means open. `wallet` also asks for a provider that takes a browser wallet."""
    reasons = []
    if not config.pay_switch():
        reasons.append("switch")
    if not launch.numbers().money_donations_open:
        reasons.append("launch")
    if not impact_config.settings().donate_enabled:
        reasons.append("donate")
    provider = payments.wallet_provider() if wallet else payments.active()
    if provider is None:
        reasons.append("provider")
    return reasons


def is_open():
    """The donate page and its checkout answer only while this is true; otherwise they are a 404."""
    return not closed_reasons()


def wallet_open():
    """The Apple Pay and Google Pay button is drawn only while this is true."""
    return not closed_reasons(wallet=True)
