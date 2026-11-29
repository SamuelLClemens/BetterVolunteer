"""The parts of the professional side, each with its own audience (G11): the keys, their names and which switch holds each. Level and certificates are part of "recognition" and "credentials" (PS1, not built, adds its own key here)."""

from django.utils.translation import gettext_lazy as _

from . import config

HOURS, ENDORSEMENTS, RECOMMENDATIONS, RECOGNITION = (
    "hours",
    "endorsements",
    "recommendations",
    "recognition",
)
PARTS = (
    (HOURS, _("Verified hours by skill and cause")),
    (ENDORSEMENTS, _("Endorsed skills")),
    (RECOMMENDATIONS, _("Recommendations")),
    (RECOGNITION, _("Badges and level")),
)
LABELS = dict(PARTS)
KEYS = tuple(key for key, _label in PARTS)
HELP = {
    HOURS: _(
        "Hours a nonprofit's team verified, added up by skill and by cause. Never a rating, a flag or a reliability number."
    ),
    ENDORSEMENTS: _(
        "Skills nonprofits endorsed, with how many endorsed each. You accepted each one."
    ),
    RECOMMENDATIONS: _(
        "Recommendations you accepted: the words, the writer's first name and role. Never the nonprofit. One you hid never shows."
    ),
    RECOGNITION: _("The badges you earned and your level."),
}


def available():
    """The keys that may show now: every part, except recommendations while their switch is off."""
    held = set() if config.recommendations_enabled() else {RECOMMENDATIONS}
    return tuple(key for key in KEYS if key not in held)
