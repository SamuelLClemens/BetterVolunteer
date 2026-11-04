"""The two notice kinds of E3a, through E4: an item of the member was hidden, or shown again. In the app only (no email); the words hold the reason's name and never the reporter, a note or a staff member."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.notify import kinds, services

from . import config

HIDDEN, SHOWN = "item_hidden", "item_shown"

_HIDDEN_TITLE = {
    "profile": gettext_lazy("Your profile was hidden from others"),
    "photo": gettext_lazy("Your photo was hidden from others"),
    "banner": gettext_lazy("Your banner was hidden from others"),
    "image": gettext_lazy("Your picture was hidden from others"),
}
_SHOWN_TITLE = {
    "profile": gettext_lazy("Your profile is shown again"),
    "photo": gettext_lazy("Your photo is shown again"),
    "banner": gettext_lazy("Your banner is shown again"),
    "image": gettext_lazy("Your picture is shown again"),
}
_LINK = ("profiles:me", {})


def hidden(facts):
    return kinds.Written(
        _HIDDEN_TITLE.get(facts["what"], _HIDDEN_TITLE["image"]),
        _("Reason: %(reason)s. Only you can see it now. Open your profile to see what you can do.")
        % {"reason": config.label(facts["reason"])},
        _LINK,
    )


def shown(facts):
    return kinds.Written(
        _SHOWN_TITLE.get(facts["what"], _SHOWN_TITLE["image"]),
        _("Our team showed it again. Who can see your profile still follows your own choice."),
        _LINK,
    )


kinds.register(
    kinds.Kind(
        HIDDEN,
        gettext_lazy("Something of yours was hidden"),
        gettext_lazy("When our team hides your profile or a picture."),
        hidden,
        email=False,
    )
)
kinds.register(
    kinds.Kind(
        SHOWN,
        gettext_lazy("Something of yours was shown again"),
        gettext_lazy("When our team shows your profile or a picture again."),
        shown,
        email=False,
    )
)


def tell(line, user_id, what):
    """One notice for each change of state (the key is the line), made in the app only."""
    kind = HIDDEN if line.to_hidden else SHOWN
    services.send(user_id, kind, key=str(line.pk), what=what, reason=line.reason)
