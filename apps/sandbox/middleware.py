"""On every sandbox page: the banner "Test site: made-up people", a noindex header and tag, and a robots.txt that disallows everything."""

import re

from django.http import HttpResponse
from django.templatetags.static import static
from django.utils.html import format_html

from . import guard

BANNER = "Test site: made-up people"
_BODY = re.compile(rb"<body[^>]*>", re.IGNORECASE)


class SandboxMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not guard.setting_on():
            return self.get_response(request)
        if request.path == "/robots.txt":
            response = HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
        else:
            response = self.get_response(request)
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if (
            response.get("Content-Type", "").startswith("text/html")
            and not response.streaming
            and b"sandbox-banner" not in response.content
        ):
            self._add_banner(response)
        return response

    @staticmethod
    def _add_banner(response):
        head = format_html(
            '<meta name="robots" content="noindex, nofollow"><link rel="stylesheet" href="{}">',
            static("sandbox/banner.css"),
        ).encode()
        banner = format_html('<div class="sandbox-banner" role="note">{}</div>', BANNER).encode()
        html = response.content.replace(b"</head>", head + b"</head>", 1)
        html = _BODY.sub(lambda m: m.group(0) + banner, html, count=1)
        response.content = html
        if response.has_header("Content-Length"):
            response.headers["Content-Length"] = str(len(html))
