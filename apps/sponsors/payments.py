"""The payment adapter: the one interface a payment provider implements to take an ad-free fee or a donation. No provider is built in and none is configured, so nothing is charged; tests register a fake one. This site never sees or stores card, bank or identity details: the provider's own page takes them."""

from dataclasses import dataclass
from typing import Protocol

from django.core.exceptions import ImproperlyConfigured

_registry = {}  # name -> provider; empty in production until a provider is chosen (legal items 67 and 69)


@dataclass(frozen=True)
class Checkout:
    url: str  # where the member goes to pay (https), on the provider's own page


class Provider(Protocol):
    name: str

    def start(self, *, reference, amount, currency, description, return_url) -> Checkout:
        """Open one payment at the provider for `amount` in minor units; `reference` is this site's id for it."""


def register(provider):
    """Make a provider available by its name. Used by tests and, later, by the chosen provider's own module."""
    if provider.name in _registry:
        raise ImproperlyConfigured(f"payment provider {provider.name} is registered twice")
    _registry[provider.name] = provider


def active():
    """The provider in use, or None while none is configured: the ad-free page then offers no payment."""
    return next(iter(_registry.values()), None)
