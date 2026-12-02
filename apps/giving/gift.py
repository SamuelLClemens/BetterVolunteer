"""What a gift card pledge works out to (BZ6): the number of cards from the total and the face value, and the remainder that buys no whole card. Worked out on each read from the two stated amounts, never typed and never stored as an amount per hour. The site holds no card code or number."""

from decimal import Decimal

from apps.benefits.wall import money

from . import config


def shown(pledge):
    """Only a gift card pledge with both amounts, while its switch is on."""
    return (
        config.gift_enabled()
        and pledge.kind == "gift_card"
        and bool(pledge.face_value_minor)
        and bool(pledge.total_minor)
    )


def _text(minor, currency):
    return money(Decimal(minor) / 100, currency) or "0"


def team_view(pledge):
    """(cards, face value text, total text, remainder text) for the business team, or None when nothing is stated yet."""
    if not shown(pledge):
        return None
    cards, rest = divmod(pledge.total_minor, pledge.face_value_minor)
    cur = pledge.currency
    return {
        "cards": cards,
        "face": _text(pledge.face_value_minor, cur),
        "total": _text(pledge.total_minor, cur),
        "remainder": _text(rest, cur) if rest else "",
    }
