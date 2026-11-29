"""Part of "Download my data" (slice SO2): the member's recaps, the kudos they gave and received (the kind and the day, never the other person), the nonprofits they follow, their choice about showing they are going, and the chat messages they wrote. Other members' names are never here."""

from apps.accounts import services as accounts

from . import config
from .models import ChatMessage, Kudos, OrgFollow, Preference, Recap


@accounts.exporter("belonging")
def export(user):
    recaps = list(Recap.objects.filter(user=user).select_related("event"))
    given = list(Kudos.objects.filter(giver=user).select_related("event"))
    received = list(Kudos.objects.filter(receiver=user).select_related("event"))
    follows = list(OrgFollow.objects.filter(user=user).select_related("org"))
    messages = list(ChatMessage.objects.filter(author=user).select_related("event"))
    preference = Preference.objects.filter(user=user).first()
    if not (recaps or given or received or follows or messages or preference):
        return None
    return {
        "recaps": [
            {
                "day": row.event.title,
                "checked_out": row.checked_out_at.isoformat(),
                "shared_with": row.shared_with,
            }
            for row in recaps
        ],
        "kudos_given": [
            {"day": row.event.title, "kind": config.kudos_label(row.kind) or row.kind}
            for row in given
        ],
        "kudos_received": [
            {"day": row.event.title, "kind": config.kudos_label(row.kind) or row.kind}
            for row in received
        ],
        "following": [
            {"nonprofit": row.org.name, "since": row.created_at.isoformat()} for row in follows
        ],
        "show_going_to_connections": bool(preference and preference.show_going),
        "chat_messages": [
            {"day": row.event.title, "written": row.created_at.isoformat(), "text": row.body}
            for row in messages
        ],
    }
