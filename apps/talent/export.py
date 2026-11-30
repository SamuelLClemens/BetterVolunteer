"""Part of "Download my data" (TL1): the member's own talent choices and what businesses and nonprofits sent them. This is the member's own copy; nothing here lets an organization download a member's record."""

from apps.accounts import services as accounts

from .models import Contact, Openness


@accounts.exporter("talent")
def export(user):
    """The member's choices and the messages and invitations that reached them, or None when there is nothing."""
    row = Openness.objects.filter(user=user).first()
    received = Contact.objects.filter(member=user, delivered=True).order_by("created_at", "id")
    if row is None and not received:
        return None
    return {
        "choices": {
            "open_to_work": row.open_to_work,
            "open_to_nonprofit_invitations": row.open_to_nonprofits,
            "parts_businesses_see": row.employer_parts,
            "parts_nonprofits_see": row.nonprofit_parts,
            "shows_area": row.share_area,
            "shows_name": row.show_name,
        }
        if row
        else None,
        "received": [
            {
                "kind": item.kind,
                "from": item.org_name,
                "role": item.role,
                "text": item.body,
                "sent": item.created_at.isoformat(),
            }
            for item in received
        ],
    }
