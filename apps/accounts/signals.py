"""Sign-in receivers: remember when each session last signed in, and let a correct emailed code or link verify the address."""

import time

from allauth.account.signals import authentication_step_completed
from django.contrib.auth.signals import user_logged_in
from django.db import IntegrityError, transaction
from django.dispatch import receiver

SESSION_KEY = "signed_in_at"


@receiver(user_logged_in)
def remember_sign_in(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        request.session[SESSION_KEY] = time.time()


@receiver(authentication_step_completed)
def code_proves_the_address(sender, request, method, user, email=None, **kwargs):
    """A correct emailed sign-in code or link proves the person reads that address.

    A user made in the admin, a shell or a script has no allauth EmailAddress row, so with mandatory
    verification allauth would send a second code after the first. The row is added as verified (and
    primary when there is none) before allauth looks, so one code is enough. An existing row is
    verified by allauth itself.
    """
    from allauth.account.models import EmailAddress

    if (
        method not in ("code", "link")
        or not email
        or email.strip().lower() != user.email.strip().lower()
    ):
        return
    if EmailAddress.objects.filter(user=user, email__iexact=user.email).exists():
        return
    primary = not EmailAddress.objects.filter(user=user, primary=True).exists()
    try:
        with transaction.atomic():
            EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=primary)
    except IntegrityError:
        pass  # a sign-in at the same moment added the row, or another account holds it: allauth decides
