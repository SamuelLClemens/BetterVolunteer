"""Remember the language a member signs in with, so a notice email is written in it."""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import translation


@receiver(user_logged_in)
def remember_language(sender, request, user, **kwargs):
    from .services import remember_language as remember

    remember(user, translation.get_language())
