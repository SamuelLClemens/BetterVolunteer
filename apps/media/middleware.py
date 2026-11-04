"""Refuses a request whose body is far larger than any upload we take (E1b), before Django reads it: the multipart reader runs in the CSRF check, ahead of every view, so a view cannot do this itself. The server has 512 MiB and Cloud Run caps a request at 32 MiB; the biggest picture we read is 10 MB."""

from django.http import HttpResponse

from .encode import MAX_BYTES

MAX_BODY = (
    MAX_BYTES + 1024 * 1024
)  # a 10 MB picture, the form's other fields and the multipart framing


class BodyLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0  # Django treats a length it cannot read as no body
        if length > MAX_BODY:
            return HttpResponse(
                "This request is too large.", status=413, content_type="text/plain; charset=utf-8"
            )
        return self.get_response(request)
