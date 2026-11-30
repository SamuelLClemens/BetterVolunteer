"""Seed: a posting limit and a block (E3b). Staff (Sol) limited Nora Newcomer for spam, so the message she sent Sam is kept but never reaches him; Sam blocked Maya Park from her public profile, so her message to him is kept and held too. Nothing is deleted, nobody is told, and no hour or offer is touched. The limit is enforced only while `restrictions_enabled` is ON (forced ON in the sandbox)."""

from apps.messaging.models import Block, Message
from apps.safety.models import RestrictionLine
from apps.sandbox import helpers
from apps.sandbox.registry import seed

LIMITED_TEXT = "Hi Sam, join my group and buy my course at a big discount."
BLOCKED_TEXT = "Sam, one more time: please read my reply about the flag."


def _held(sender, recipient, text):
    """One undelivered message, found by its words so a second run adds nothing."""
    Message.objects.get_or_create(
        sender=sender,
        recipient=recipient,
        body=text,
        defaults={"market": "US", "delivered": False},
    )


@seed("Posting limit and block (E3b)", order=48)
def limits():
    nora, maya, sam = helpers.user("new"), helpers.user("maya"), helpers.user("seasoned")
    sol = helpers.user("staff")
    if not RestrictionLine.objects.filter(member=nora).exists():
        RestrictionLine.objects.create(
            member=nora, restricted=True, reason="spam", note="Sandbox: made-up limit.", by=sol
        )
    Block.objects.get_or_create(blocker=sam, blocked=maya)
    _held(nora, sam, LIMITED_TEXT)
    _held(maya, sam, BLOCKED_TEXT)
