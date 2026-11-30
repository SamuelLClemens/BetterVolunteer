"""Part of "Download my data" (slice SO3): the member's answers to socials (the day, the business, going or not for me). No other person's name is here."""

from apps.accounts import services as accounts

from .models import Reply


@accounts.exporter("socials")
def export(user):
    rows = list(Reply.objects.filter(user=user).select_related("social__org", "social__event"))
    if not rows:
        return None
    return {
        "replies": [
            {
                "day": row.social.event.title,
                "business": row.social.org.name,
                "answer": row.answer,
                "answered": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
