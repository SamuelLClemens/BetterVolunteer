"""Registry lookups: the country adapters, keyed by ISO country code. A country with no adapter keeps the manual review flow."""

from .base import InvalidIdentifier
from .il import IsraelAdapter
from .us import UnitedStatesAdapter

__all__ = ["ADAPTERS", "InvalidIdentifier", "adapter_for"]

ADAPTERS = {adapter.country: adapter for adapter in (UnitedStatesAdapter(), IsraelAdapter())}


def adapter_for(country):
    """The adapter for an ISO country code, or None when the country has none."""
    return ADAPTERS.get(country)
