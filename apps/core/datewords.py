"""One place that adapts a date format to the month words of the active language: the genitive month beside a day (ru, uk) and lower-case short months (es, fr, pt-br, ru, uk)."""

from django.utils import formats, translation

# Languages that write the month in the genitive beside a day: "20 декабря", not "20 декабрь".
GENITIVE = ("ru", "uk")
# Languages whose short months are lower case. Django's `M` capitalises them ("Dic", "Déc"); `b` keeps Django's own lower-case word.
LOWER_SHORT = ("ru", "uk", "es", "fr", "pt-br")


def adapt(fmt: str, lang: str) -> str:
    """The date format `fmt` (Django's letters) for language `lang`; English and German come back unchanged."""
    code = (lang or "").lower()
    if code in GENITIVE and "j" in fmt:
        fmt = fmt.replace("F", "E")
    if code in LOWER_SHORT:
        fmt = fmt.replace("M", "b")
    return fmt


def wdate_format(value, fmt: str) -> str:
    """`date_format` with the format adapted to the active language."""
    return formats.date_format(value, adapt(fmt, translation.get_language()))
