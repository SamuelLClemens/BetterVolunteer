"""A half-finished code entry in the session: what Cancel clears, and the one entry that Log in or Join may keep."""

import time

from allauth.account.internal.flows.email_verification_by_code import (
    EMAIL_VERIFICATION_CODE_SESSION_KEY,
)
from allauth.account.internal.stagekit import LOGIN_SESSION_KEY, clear_login
from allauth.account.stages import EmailVerificationStage, LoginByCodeStage

# Opening Log in or Join again keeps its own code entry for this long; anything older starts clean.
GRACE_SECONDS = 180

# Which door each waiting stage belongs to (allauth keeps the stage in the stashed login).
DOORS = {EmailVerificationStage.key: "join", LoginByCodeStage.key: "login"}


def clear_emailed_code(request):
    """Forget only the emailed-code state of a join (a login code entry, if any, stays)."""
    request.session.pop(EMAIL_VERIFICATION_CODE_SESSION_KEY, None)


def clear(request):
    """Forget every half-finished sign-in: the stashed login and the emailed-code state."""
    clear_login(request)
    clear_emailed_code(request)


def waiting(request):
    """The door ("join" or "login") whose code page can open right now, or None.

    Only a young entry counts, and a join also needs its emailed-code state: an entry that
    cannot be finished is never reported, so nothing links to a dead code page.
    """
    stashed = request.session.get(LOGIN_SESSION_KEY)
    if not isinstance(stashed, dict):
        return None
    try:
        young = time.time() - float(stashed["initiated_at"]) <= GRACE_SECONDS
        door = DOORS.get(stashed["state"]["stages"]["current"])
    except (KeyError, TypeError, ValueError):
        return None
    if not young or door is None:
        return None
    if door == "join" and not isinstance(
        request.session.get(EMAIL_VERIFICATION_CODE_SESSION_KEY), dict
    ):
        return None
    return door


def settle(request, door, *, start=False):
    """Run when Log in or Join opens: keep a young entry of the same door (returned), clear the rest.

    `start` is a form being sent: the person begins again, so nothing is kept.
    """
    kept = None if start else waiting(request)
    if kept != door:
        clear(request)
        return None
    return kept
