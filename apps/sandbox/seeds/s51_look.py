"""Seed (PV1c): Sam's profile layout, so docs/TESTING.md can check it: the green accent, Endorsements moved above Skills and hidden from everyone else (it was his alone already, so no other test line changes), and his first earned badge pinned. He has no guide avatar; a test line chooses one on /en/profile/look/."""

from apps.profiles import look, sections
from apps.profiles import services as profiles
from apps.sandbox import helpers
from apps.sandbox.registry import seed


@seed("profile layout: Sam's accent, order, hidden part and pinned badge (PV1c)", order=51)
def layout():
    sam = helpers.user("seasoned")
    profile = profiles.profile_for(sam)
    profile.block_order, profile.hidden_blocks, profile.avatar_pose = [], [], ""
    profile.save(update_fields=["block_order", "hidden_blocks", "avatar_pose"])
    look.set_accent(sam, "leaf")
    look.move(sam, "endorsements", -1)
    look.set_hidden(sam, "endorsements", True)
    view = profiles.build(profiles.profile_for(sam), sections.ALL)
    options = look.PINS["badge"].options(view)
    if options:  # Regular, from his weeks in a row
        look.set_pin(sam, "badge", options[0][0], view)
    else:
        look.set_pin(sam, "", "", view)
