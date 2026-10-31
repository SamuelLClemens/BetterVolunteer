"""Name folding for search (H1): one plain form for the typed words and for the stored names, so a Hebrew final letter, the register's tilde or a quote mark never hides an entry."""

import re

from django.db.models import Value
from django.db.models.functions import Lower, Replace

FINALS = {
    "ך": "כ",
    "ם": "מ",
    "ן": "נ",
    "ף": "פ",
    "ץ": "צ",
}  # a Hebrew letter written differently at the end of a word
DROPPED = "\"'~,.-()״׳"  # quotes, brackets and the tilde the register writes for a quote or a comma: ע"ר, ע~ר and ער are one name
HEBREW = re.compile("[֐-׿~]")
VOWELS = re.compile("[֑-ׇ]")  # vowel and cantillation marks, which names in the register do not carry
COUNTRIES = ("IL",)  # the registers whose names are in Hebrew: a Hebrew word can match only these


def fold(text):
    """The typed text in its plain form: lower case, without marks, quotes or the tilde, Hebrew letters in their ordinary shape."""
    text = VOWELS.sub("", str(text or "")).casefold()
    return "".join(FINALS.get(char, char) for char in text if char not in DROPPED)


def needs_fold(word):
    """True for a word in Hebrew script (or with the register's tilde): these are matched on the folded names, which costs more, so only on the small Israeli table."""
    return bool(HEBREW.search(word))


def folded(field):
    """The same folding done by the database on a column, for `annotate`."""
    expression = Lower(field)
    for char in DROPPED:
        expression = Replace(expression, Value(char), Value(""))
    for final, plain in FINALS.items():
        expression = Replace(expression, Value(final), Value(plain))
    return expression
