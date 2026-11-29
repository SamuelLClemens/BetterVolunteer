"""The About explainer's switch (TR3): reads data/explainer.json. The explainer shows on the About page only while `enabled` is true; the page itself, its gate and its words are untouched (public.py)."""

from apps.core import data


def enabled():
    """True when the owner has switched the explainer on (it ships OFF: legal items 290 to 293)."""
    return bool(data.load("explainer").get("enabled"))
