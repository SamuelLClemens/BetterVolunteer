"""The words a pledge may not use (BZ4): no price per hour and no reward that grows with hours (owner ruling of 2026-11-30, legal item 561), and no points or crypto (the kind list is closed). A refusal here is a plain sentence; staff read every approved text as well."""

import re

HOURS_MONEY = re.compile(
    r"\bper\s+(?:volunteer(?:ed|ing)?\s+)?(?:hour|hr)s?\b"
    r"|\bhourly\b"
    r"|\b(?:hour|hr)s?\s+(?:rate|wage)\b|\b(?:rate|wage)s?\s+(?:for|of)\s+(?:an?\s+)?(?:hour|hr)\b"
    r"|\b(?:each|every)\s+(?:volunteer(?:ed|ing)?\s+)?(?:hour|hr)\b"
    r"|/\s*(?:hour|hr|h)\b"
    r"|\ban\s+hour\s+of\s+volunteer"
    r"|לשעה|לכל\s+שעה",
    re.IGNORECASE,
)
NOT_ALLOWED = re.compile(
    r"\b(?:points?|crypto(?:currency)?|bitcoin|ethereum|tokens?|usdt|usdc)\b", re.IGNORECASE
)


def refusal(*texts):
    """A sentence saying why these texts may not be stated, or "" when they may."""
    joined = " ".join(texts)
    if HOURS_MONEY.search(joined):
        return (
            "A pledge is never an amount for volunteer hours: take out any price or rate per hour."
        )
    if NOT_ALLOWED.search(joined):
        return "A pledge cannot offer cash, points or crypto: choose one of the listed kinds."
    return ""
