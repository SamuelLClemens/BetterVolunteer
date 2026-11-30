"""The host waiver and the participant risk statement of event proposals (slice EV1). PLACEHOLDER WORDING: legal items in docs/PLAN.md (EV1) hold it for Omer Hanegbi or Omri Siri; nothing here is a legal answer. Each text has a version, saved with every acceptance, so a later wording never rewrites an earlier acceptance."""

from django.utils.translation import gettext_lazy as _

HOST_VERSION = "host-placeholder-1"
RISK_VERSION = "risk-placeholder-1"

HOST_TITLE = _("Host statement (placeholder)")
HOST_BODY = _(
    "PLACEHOLDER, pending legal review. I propose this volunteer day as its host. I confirm that the place is public, that I am 18 or older, and that I am responsible for what I describe. Better Volunteer is a marketplace and network that connects people; it does not run, supervise or insure this day."
)
RISK_TITLE = _("Taking part (placeholder)")
RISK_BODY = _(
    "PLACEHOLDER, pending legal review. I am 18 or older. I take part in this volunteer day at my own risk. Better Volunteer connects people and does not run, supervise or insure the day."
)
