"""The security contact file at /.well-known/security.txt (RFC 9116): the role address to report a vulnerability to and the day the file stops being valid; a test fails once that day is past, which is the reminder to renew it."""

from django.http import HttpResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.core import seo

CONTACT = "mailto:security@bettervolunteer.org"  # a role address, never a person's
EXPIRES = "2027-09-30T00:00:00Z"  # RFC 9116 asks for under a year ahead; renew before it passes


def body(request):
    """The file's lines: Contact, Expires, languages and the canonical address."""
    return (
        f"Contact: {CONTACT}\n"
        f"Expires: {EXPIRES}\n"
        "Preferred-Languages: en\n"
        f"Canonical: {seo.origin(request)}/.well-known/security.txt\n"
    )


@require_safe
@cache_control(public=True, max_age=3600)
def security_txt(request):
    """Plain text, outside the language prefixes."""
    return HttpResponse(body(request), content_type="text/plain; charset=utf-8")
