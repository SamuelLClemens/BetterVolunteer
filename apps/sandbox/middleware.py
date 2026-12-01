"""On every sandbox page: the banner "Test site: made-up people" with the master key (who you are, Switch person; switcher.py), a noindex header and tag, and a robots.txt that disallows everything."""

import re

from django.http import HttpResponse
from django.templatetags.static import static
from django.utils.html import format_html

from . import guard, switcher

BANNER = switcher.TITLE
_BODY = re.compile(rb"<body[^>]*>", re.IGNORECASE)


class SandboxMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not guard.setting_on():
            return self.get_response(request)
        # A compressed page cannot take the banner (GuardedGZipMiddleware gzips a visitor's public pages),
        # so the sandbox asks for plain pages: before this, a signed-out visitor's browser never saw the banner.
        request.META.pop("HTTP_ACCEPT_ENCODING", None)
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
            self._add_banner(request, response)
        return response

    @staticmethod
    def _add_banner(request, response):
        head = format_html(
            '<meta name="robots" content="noindex, nofollow"><link rel="stylesheet" href="{}">',
            static("sandbox/banner.css"),
        ).encode()
        # The switch appears only on a named sandbox host, where its addresses answer; elsewhere the plain banner.
        inner = switcher.bar(request) if guard.host_named(request) else BANNER
        banner = format_html(
            '<div class="sandbox-banner" dir="ltr" lang="en" role="region" aria-label="Test site">{}</div>',
            inner,
        ).encode()
        html = response.content.replace(b"</head>", head + b"</head>", 1)
        html = _BODY.sub(lambda m: m.group(0) + banner, html, count=1)
        response.content = html
        if response.has_header("Content-Length"):
            response.headers["Content-Length"] = str(len(html))
