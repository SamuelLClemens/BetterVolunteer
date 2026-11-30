"""The wallets that can hold the member card (D6). A wallet is one entry of PROVIDERS: its switch test, its button label and its URL name. Adding Apple Wallet later means one module that turns `passdata.PassData` into a .pkpass, one view, one entry here and its own switch; nothing in the card page or the pass data changes. Apple is not built (item 586)."""

from dataclasses import dataclass

from django.urls import reverse

from apps.core import paper

from . import walletconfig


@dataclass(frozen=True)
class Provider:
    key: str
    label: str
    url_name: str
    ready: callable  # True when the switch is on and everything the wallet needs is set


def _google_ready():
    return (
        walletconfig.settings().google_enabled
        and walletconfig.google_credentials() is not None
        and paper.settings().card_print_enabled  # the pass carries the printed card link
    )


PROVIDERS = {
    "google": Provider("google", "Add to Google Wallet", "rewards:wallet_google", _google_ready),
}


def available():
    """The providers whose button may show now; none while every switch is off."""
    return [p for p in PROVIDERS.values() if p.ready()]


def url_of(provider):
    return reverse(provider.url_name)
