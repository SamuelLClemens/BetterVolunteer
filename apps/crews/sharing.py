"""Ways to hand a link to a friend (slice SO1): WhatsApp, a text message and an email, each a plain address the person's own app opens. The site sends nothing, keeps no contact and asks for no contact book."""

from urllib.parse import quote


def links(text, subject):
    """The three share addresses for one message; `text` carries the link."""
    return {
        "whatsapp": "https://wa.me/?text=" + quote(text, safe=""),
        "sms": "sms:?&body=" + quote(text, safe=""),
        "email": "mailto:?subject=" + quote(subject, safe="") + "&body=" + quote(text, safe=""),
    }
