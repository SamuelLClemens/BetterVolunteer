"""The notice kind of the Find page's saved search (FD1): a digest of new opportunities that match what the member saved. It leads to the saved search and carries a one-click stop."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext

from .kinds import FIND_DIGEST, Kind, Written, register


def find_digest(facts):
    count = facts["count"]
    title = ngettext(
        "%(count)d new volunteer opportunity matches your saved search",
        "%(count)d new volunteer opportunities match your saved search",
        count,
    ) % {"count": count}
    lines = "; ".join(facts["titles"])
    more = count - len(facts["titles"])
    body = _("New: %(titles)s.") % {"titles": lines}
    if more > 0:
        body += " " + ngettext("And %(n)d more.", "And %(n)d more.", more) % {"n": more}
    return Written(
        title,
        body,
        ("nearme:find_open", {"token": facts["token"]}),
        ("nearme:find_stop", {"token": facts["token"]}),
    )


register(
    Kind(
        FIND_DIGEST,
        gettext_lazy("New opportunities that match a search you saved"),
        gettext_lazy(
            "A daily or weekly digest for each search you saved on the Find page, only when something new matches, and at most two a day in all. Every email has a link that stops that search at once."
        ),
        find_digest,
    )
)
