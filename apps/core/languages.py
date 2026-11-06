"""Which languages are live: the ones the link tags and the sitemap offer to search engines. One function answers it; slice L5a backs it with data/languages.json (live means fully translated and reviewed), until then English and Hebrew."""

from django.conf import settings

# Slice L5a replaces this tuple with the "live" entries of data/languages.json. Nothing else in the code names a live language.
LIVE = ("en", "he")


def live_languages():
    """The live language codes in the order of settings.LANGUAGES, so English comes first and is the default."""
    return tuple(code for code, _name in settings.LANGUAGES if code in LIVE)
