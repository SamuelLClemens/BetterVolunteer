"""Template context for the member menu: how many received messages are unread (slice M2). Only for a signed-in member who may use messaging, and only while the switch is on."""

from apps.core import markets
from apps.notify import services as notices

from . import config, services


def unread(request):
    user = getattr(request, "user", None)
    if not config.enabled() or user is None or not user.is_authenticated or user.pk is None:
        return {}
    if not services.may_send(user):
        return {}
    unread_messages = services.unread_count(user, markets.of(request))
    return {
        "msg_inbox": True,
        "msg_unread": unread_messages,
        "account_unread": unread_messages
        + notices.unread_count(user),  # the chip on the menu button
    }
