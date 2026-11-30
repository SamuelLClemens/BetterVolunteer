"""Invite via WhatsApp (slice WA1): the message and the `https://wa.me/?text=` address that opens the person's own WhatsApp with it, for the site and for one volunteer day. The person sends it from their own phone: the site sends nothing, uses no WhatsApp API, and reads or keeps no phone number or contact. The text holds the public page address (and a day's public title), never a name, an email, hours or an invite code."""

from urllib.parse import quote

from django.urls import reverse
from django.utils.translation import gettext

TITLE_MAX = 80


def address(text):
    """The WhatsApp address for a message: no number in it, so the person picks the chat in their own app."""
    return "https://wa.me/?text=" + quote(text, safe="")


def site_invite(request):
    """The invitation to join the site: its text, the public address it carries and the WhatsApp address."""
    url = request.build_absolute_uri(reverse("pages:home"))
    text = gettext(
        "Better Volunteer helps people find volunteer days and keep track of their hours. You are welcome to join: %(url)s"
    ) % {"url": url}
    return {"text": text, "url": url, "whatsapp": address(text)}


def day_invite(request, event):
    """The invitation to one volunteer day, or None unless the day is open and its nonprofit approved (a page only the team can see is never offered)."""
    if event.is_cancelled or event.has_ended or not event.org.is_approved:
        return None
    url = request.build_absolute_uri(event.get_absolute_url())
    title = event.title if len(event.title) <= TITLE_MAX else event.title[: TITLE_MAX - 1] + "…"
    text = gettext(
        "There is a volunteer day on Better Volunteer that you might like: %(title)s. See it and sign up: %(url)s"
    ) % {"title": title, "url": url}
    return {"text": text, "url": url, "whatsapp": address(text)}
