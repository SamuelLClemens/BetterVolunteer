"""The payment adapter: the one interface a payment provider implements to take an ad-free fee or a donation. No provider is built in and none is configured, so nothing is charged; tests register a fake one. This site never sees or stores card, bank or identity details: the provider's own page takes them."""

from dataclasses import dataclass
from typing import Protocol

from django.core.exceptions import ImproperlyConfigured

_registry = {}  # name -> provider; empty in production until a provider is chosen (legal items 68 and 70)


@dataclass(frozen=True)
class Checkout:
    url: str  # where the member goes to pay (https), on the provider's own page


class Provider(Protocol):
    name: str

    def start(self, *, reference, amount, currency, description, return_url) -> Checkout:
        """Open one payment at the provider for `amount` in minor units; `reference` is this site's id for it."""


@dataclass(frozen=True)
class WalletResult:
    paid: bool  # the provider confirmed the charge; anything else leaves the payment pending or failed


class WalletProvider(Protocol):
    """A provider that also takes a browser wallet (Apple Pay, Google Pay) through the Payment Request API. Optional: a provider with no such methods only offers its checkout page (BZ8b scaffold; legal items 587 to 589)."""

    def wallet_methods(self) -> list:
        """The `supportedMethods` entries for the browser, each {"supportedMethods": url, "data": {...}} with the provider's own public identifiers. Never a secret."""

    def complete_wallet(self, *, reference, amount, currency, details) -> WalletResult:
        """Charge what the wallet returned in `details` for the payment `reference`. The site never reads or stores `details`."""


def register(provider):
    """Make a provider available by its name. Used by tests and, later, by the chosen provider's own module."""
    if provider.name in _registry:
        raise ImproperlyConfigured(f"payment provider {provider.name} is registered twice")
    _registry[provider.name] = provider


def active():
    """The provider in use, or None while none is configured: the ad-free page then offers no payment."""
    return next(iter(_registry.values()), None)


def wallet_provider():
    """The active provider when it takes a browser wallet, else None (no button is drawn)."""
    provider = active()
    ok = callable(getattr(provider, "wallet_methods", None)) and callable(
        getattr(provider, "complete_wallet", None)
    )
    return provider if ok else None
