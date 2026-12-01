"""The notice kind of the "your next day" email (V2): after a verified hour, the member's next volunteer day, the one they joined or else one open day of their country. A member's choice on /settings/notices/ turns the email off, and then no notice of this kind is made at all."""

from datetime import date

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.notify.kinds import Kind, Written, register

NEXT_DAY = "next_day"  # stored on every notice of this kind, so it never changes


def next_day(facts):
    """Words from the stored facts only: a day's title, its nonprofit's public name and its date."""
    words = {
        "title": facts["title"],
        "org": facts["org"],
        "date": date_format(date.fromisoformat(facts["on"]), "DATE_FORMAT"),
    }
    if facts.get("joined"):
        body = _(
            "Thank you for your verified hours. Your next day is %(title)s with %(org)s on %(date)s."
        )
    else:
        body = _(
            "Thank you for your verified hours. A day that could be your next: %(title)s with %(org)s on %(date)s."
        )
    return Written(
        _("Your next day: %(title)s") % words, body % words, ("events:detail", {"pk": facts["day"]})
    )


register(
    Kind(
        NEXT_DAY,
        gettext_lazy("Your next day"),
        gettext_lazy(
            "After a verified hour, at most one email every two weeks with your next volunteer day: the one you joined, or one that suits you. Turn it off here and none is made."
        ),
        next_day,
    )
)
