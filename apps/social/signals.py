"""Sign-up receiver: a new account made in a browser that had opened an invite link counts for the person who invited them."""

from allauth.account.signals import user_signed_up
from django.dispatch import receiver

from . import invite


@receiver(user_signed_up)
def friend_joined(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        invite.record_signup(request, user)
