"""Remember when each session last signed in, so sensitive actions can ask for a recent sign-in."""

import time

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

SESSION_KEY = "signed_in_at"


@receiver(user_logged_in)
def remember_sign_in(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        request.session[SESSION_KEY] = time.time()
