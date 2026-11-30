"""Seed: talent search (TL1). Sam Seasoned turns on "Open to work" and "Open to nonprofit invitations", shows his verified hours, endorsements and badges to both sides and his name, and shares his area; Maya Park stays out, so a search proves that a member who did not opt in is never found. Sunrise Cafe (Bea Brewer) and Riverside Garden Collective (Gus) are the searchers. No hour, rating or message is added. All values are made up."""

from apps.professional import parts
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.talent import choices
from apps.talent.models import Openness

SHOWN = [parts.HOURS, parts.ENDORSEMENTS, parts.RECOGNITION]


@seed("Talent search: Sam is open to work and to nonprofit invitations (TL1)", order=82)
def talent():
    sam = helpers.user("seasoned")
    row = Openness.objects.filter(user=sam).first()
    values = {
        "open_to_work": True,
        "open_to_nonprofits": True,
        "employer_parts": SHOWN,
        "nonprofit_parts": SHOWN,
        "share_area": True,
        "show_name": True,
    }
    if row is None:
        Openness.objects.create(user=sam, ref=choices.new_ref(), **values)
    else:
        Openness.objects.filter(pk=row.pk).update(**values)
