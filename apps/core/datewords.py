"""One place that adapts a date format to the month words of the active language: the genitive month beside a day (ru, uk), lower-case short months (es, fr, pt-br, ru, uk) and a lower-case month inside a sentence (ru, uk, vi)."""

from django.utils import formats, translation

# Languages that write the month in the genitive beside a day: "20 декабря", not "20 декабрь".
GENITIVE = ("ru", "uk")
# Languages whose short months are lower case. Django's `M` capitalises them ("Dic", "Déc"); `b` keeps Django's own lower-case word.
LOWER_SHORT = ("ru", "uk", "es", "fr", "pt-br")


# Languages whose month name, which Django's locale capitalises ("Декабрь", "Tháng 12"; pt-br is already lower case in config/locale), is lower case inside a sentence.
LOWER_IN_SENTENCE = ("ru", "uk", "vi")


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


def wdate_sentence(value, fmt: str) -> str:
    """`wdate_format` for a date placed inside a sentence: the first letter is lower case in ru, uk and vi. A heading or a line start uses `wdate_format`."""
    text = wdate_format(value, fmt)
    if (translation.get_language() or "").lower() in LOWER_IN_SENTENCE and text:
        text = text[0].lower() + text[1:]
    return text
