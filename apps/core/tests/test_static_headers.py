"""BVA-02: every static file type WhiteNoise serves (it answers before our middleware) carries Cross-Origin-Resource-Policy; a real WhiteNoise instance is given the site's own header function and asked for one file of each of five types."""

from pathlib import Path

import pytest
from django.conf import settings
from django.test import RequestFactory
from whitenoise import WhiteNoise

ROOT = Path(settings.BASE_DIR)
BASES = [ROOT / "static", *sorted(ROOT.glob("apps/*/static"))]


def _one_file(ext):
    for base in BASES:
        hit = next(iter(sorted(base.rglob(f"*.{ext}"))), None)
        if hit:
            return base, hit
    return None, None


EXTS = ("css", "js", "svg", "woff2", "webp")


def _serve(ext):
    base, hit = _one_file(ext)
    assert hit is not None, f"no .{ext} file found under a static folder"
    app = WhiteNoise(
        None,
        root=str(base),
        prefix="static/",
        add_headers_function=settings.WHITENOISE_ADD_HEADERS_FUNCTION,
    )
    environ = RequestFactory().get("/static/" + hit.relative_to(base).as_posix()).environ
    seen = {}

    def start_response(status, headers, exc_info=None):
        seen["status"] = status
        seen["headers"] = {k.lower(): v for k, v in headers}

    list(app(environ, start_response))
    return seen


@pytest.mark.parametrize("ext", EXTS)
def test_static_file_carries_the_resource_policy(ext):
    seen = _serve(ext)
    assert seen["status"].startswith("200"), seen
    assert (
        seen["headers"]["cross-origin-resource-policy"]
        == settings.CROSS_ORIGIN_RESOURCE_POLICY
        == "same-origin"
    )
