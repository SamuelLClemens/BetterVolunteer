"""The share card and links of the level-up page (GM1): one sentence about the level and the public levels page, as a WhatsApp link, an email link and the plain address. Nothing is sent from our server and no name, hours or profile are in it. It shows only while `share_enabled` is on and the member is not a minor (`minors.may_share`)."""

from urllib.parse import quote

from django.urls import reverse
from django.utils.translation import gettext


def card(request, level):
    """The sentence, the public address and the two share links for a level."""
    address = request.build_absolute_uri(reverse("pages:levels"))
    text = gettext(
        "I just reached %(fruit)s level on Better Volunteer, one verified volunteer hour at a time."
    ) % {"fruit": level.fruit_name}
    subject = gettext("My Better Volunteer level")
    return {
        "text": text,
        "url": address,
        "whatsapp": "https://wa.me/?text=" + quote(f"{text} {address}"),
        "email": "mailto:?subject=" + quote(subject) + "&body=" + quote(f"{text}\n{address}"),
    }
