"""Part of "Download my data" (slice M2): the messages the member sent and received (a message a block kept from its recipient is still the sender's own), their drafts and queued messages, who they blocked and their reports. Never who blocked them."""

from apps.accounts import services as accounts

from .models import Block, Draft, Message, MessageReport, QueuedMessage


@accounts.exporter("messaging")
def export(user):
    return {
        "sent": [
            {"market": m.market, "body": m.body, "sent": m.created_at.isoformat()}
            for m in Message.objects.filter(sender=user).order_by("id")
        ],
        "received": [
            {"market": m.market, "body": m.body, "sent": m.created_at.isoformat()}
            for m in Message.objects.filter(recipient=user, delivered=True).order_by("id")
        ],
        "drafts": [
            {"to": d.target, "body": d.body, "saved": d.updated_at.isoformat()}
            for d in Draft.objects.filter(author=user).order_by("id")
        ],
        "queued_for_nonprofits": [
            {
                "nonprofit": q.org_name,
                "country": q.country,
                "body": q.body,
                "sent": q.created_at.isoformat(),
            }
            for q in QueuedMessage.objects.filter(sender=user)
        ],
        "blocked_members": Block.objects.filter(blocker=user).count(),
        "reports_made": [
            {"reason": r.reason, "sent": r.created_at.isoformat()}
            for r in MessageReport.objects.filter(reporter=user)
        ],
    }
