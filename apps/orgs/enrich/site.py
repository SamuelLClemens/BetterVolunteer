"""Visits one nonprofit's own website politely (R3): robots.txt first, then the front page only, then its logo and cover picture. Through the shared SSRF guard (https, public addresses only, size and time caps), under a fixed user agent that says who we are."""

import io
import logging
import time
from urllib import robotparser
from urllib.parse import urlsplit

from PIL import Image

from apps.external import netguard
from apps.media import encode

from . import clean, page
from .config import USER_AGENT, settings

logger = logging.getLogger(__name__)

CRAWLER = "BetterVolunteerBot"
HTML = "text/html,application/xhtml+xml;q=0.9"
IMAGES = "image/jpeg,image/png,image/webp;q=0.9"


class Visit:
    """One visit: the budget is shared by every request, robots.txt is read once per host."""

    def __init__(self):
        self.deadline = time.monotonic() + settings().site_timeout_seconds
        self.robots = {}

    def _get(self, url, accept, max_bytes):
        left = self.deadline - time.monotonic()
        if left <= 0.5:
            return 0, b""
        try:
            _url, status, body = netguard.get(
                url, accept=accept, agent=USER_AGENT, max_bytes=max_bytes, timeout=left
            )
        except netguard.FetchError:
            return 0, b""
        return status, body

    def allowed(self, url):
        """True when the host's robots.txt lets our crawler read this path. No robots.txt (404) allows; any other failure forbids."""
        host = urlsplit(url).hostname or ""
        if host not in self.robots:
            status, body = self._get(f"https://{host}/robots.txt", "text/plain", 200_000)
            rules = robotparser.RobotFileParser()
            if status == 200:
                rules.parse(body.decode("utf-8", "replace").splitlines())
            elif status in (404, 410):
                rules.parse([])
            else:
                rules.disallow_all = True
            self.robots[host] = rules
        return self.robots[host].can_fetch(CRAWLER, url)

    def image(self, url, want, min_side, side, max_bytes):
        """The bytes of one picture the page named, or None: robots allows it, it is a JPEG, PNG or WebP of a sensible size and shape. `want` is "logo" or "cover"."""
        if url.startswith("http://"):
            url = (
                "https://" + url[7:]
            )  # the guard reads https only; a site that serves its picture over http usually serves https too
        if not url or not self.allowed(url):
            return None
        status, body = self._get(url, IMAGES, max_bytes)
        if status != 200 or encode.sniff(body[:12]) is None:
            return None
        try:
            with Image.open(io.BytesIO(body)) as picture:
                width, height = picture.size
        except Exception as error:  # noqa: BLE001
            logger.warning("picture could not be read: %s", type(error).__name__)
            return None
        if want == "cover" and (width < min_side or width < height * 1.1):
            return None
        if want == "logo" and min(width, height) < min_side:
            return None
        return body

    def front_page(self, website):
        """{description, phone, email, logo, cover} read from the homepage, or {}. Only "/" is requested."""
        home = clean.website(website)
        if not home or not self.allowed(home):
            return {}
        status, body = self._get(home, HTML, settings().site_max_bytes)
        if status != 200:
            return {}
        return page.parse(body.decode("utf-8", "replace"), home)
