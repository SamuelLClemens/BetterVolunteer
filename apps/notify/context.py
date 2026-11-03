"""Template context for the header menu: how many notices the signed-in member has not read."""

from . import services


def unread(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"notice_unread": services.unread_count(user)}
