"""Which flag a language shows (BV-HDR1, owner's choice of 2026-12-11: one per language): the one small table to change. A language with no entry shows the globe icon and its code; the owner picks any further flag."""

LANGUAGE_FLAGS = {
    "en": "us",
    "he": "il",
}  # only flags drawn in core/_flag.html (plain shapes made for this site)


def flag_for(language):
    """The name of the flag for this language, or "" (the globe is drawn instead). Never a guess for a language spoken in many countries."""
    return LANGUAGE_FLAGS.get(str(language).split("-")[0], "")
