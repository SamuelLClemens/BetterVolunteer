"""Which flag a language shows (BV-HDR1; the owner chose one per language on 2026-12-11 and the seven further flags on 2026-12-17; vn, ph, kr, ua and et for the five of BV-LANG2, 2026-12-20): the one small table to change. Arabic, spoken in many countries, has no entry by the owner's choice: it shows the globe icon."""

LANGUAGE_FLAGS = {
    "en": "us",
    "he": "il",
    "ru": "ru",
    "es": "es",
    "fr": "fr",
    "pt": "br",
    "de": "de",
    "zh": "cn",
    "hi": "in",
    "vi": "vn",
    "tl": "ph",
    "ko": "kr",
    "uk": "ua",
    "am": "et",
}  # only flags drawn in core/_flag.html (plain shapes made for this site)


def flag_for(language):
    """The name of the flag for this language, or "" (the globe is drawn instead)."""
    return LANGUAGE_FLAGS.get(str(language).split("-")[0], "")
