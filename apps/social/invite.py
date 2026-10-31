"""Invite a friend: the page link and the WhatsApp and text message links that carry it (never a contact upload, nothing about the inviter), the code kept when a friend lands, and the count of friends who joined."""

from urllib.parse import quote

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from .models import Preference, Referral

SESSION_KEY = "social_invite_code"


def links(url):
    """The invite as a message and its two ways out. The text holds no name, hours or nonprofit and makes no promise about rewards; each link opens the person's own app with it filled in, and nothing leaves this server."""
    text = _(
        "I use Better Volunteer to log my volunteer hours. You are welcome to join: %(url)s"
    ) % {"url": url}
    return {
        "url": url,
        "text": text,
        "whatsapp": f"https://wa.me/?text={quote(text, safe='')}",
        "sms": f"sms:?&body={quote(text, safe='')}",
    }


def remember(request, code):
    """Keep a real invite code for a sign-up that may follow in this browser; an unknown code is ignored without a word, so the page cannot be used to find out who is a member."""
    if Preference.objects.filter(code=code).exists():
        request.session[SESSION_KEY] = code


def record_signup(request, user):
    """Count a new account for the person whose link this browser opened. Never the person themselves, and each account counts once."""
    code = request.session.pop(SESSION_KEY, None)
    if not code:
        return None
    inviter = Preference.objects.filter(code=code, user__is_active=True).first()
    if inviter is None or inviter.user_id == user.pk:
        return None
    try:
        with transaction.atomic():
            return Referral.objects.get_or_create(
                invitee=user, defaults={"inviter_id": inviter.user_id}
            )[0]
    except IntegrityError:
        return None  # the same account counted at the same moment


def people_joined(user):
    """How many friends joined through this person's link (the inviter is never told who)."""
    return Referral.objects.filter(inviter=user).count()
