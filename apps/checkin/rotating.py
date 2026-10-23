"""The venue's rotating check-in code: a short-lived signed token for one volunteer day, drawn as a QR code (signed with the site's secret key; nothing is stored)."""

import segno
from django.core import signing
from django.utils.safestring import mark_safe

SALT = "checkin.qr"
MAX_AGE_SECONDS = 120  # a code on a screen or a photo of it stops working after two minutes
ROTATE_SECONDS = 30  # the screen at the venue draws a new code this often


def make(event):
    """The token for this day, stamped with the time it was made."""
    return signing.TimestampSigner(salt=SALT).sign(str(event.pk))


def event_pk(token):
    """The day a fresh, genuine token belongs to, or None when it is forged, mangled or expired."""
    try:
        return int(signing.TimestampSigner(salt=SALT).unsign(token, max_age=MAX_AGE_SECONDS))
    except (signing.BadSignature, ValueError):
        return None


def svg(url):
    """The address as an inline SVG QR code: dark on white, so scanners read it in either theme."""
    code = segno.make(url, error="m", micro=False)
    markup = code.svg_inline(scale=1, border=4, dark="#000000", light="#ffffff", omitsize=True)
    return mark_safe(markup)  # noqa: S308  (the markup is generated here from our own address)
