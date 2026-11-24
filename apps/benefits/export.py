"""Part of "Download my data" (G5, G6): the member's benefits-safe setting, every unit held for them with its offer, business, value and what became of it (a donated unit shows as donated, given to a member or went back, never to whom), and every nomination made for them."""

from apps.accounts import services as accounts

from .models import Nomination, Preference, Reservation


@accounts.exporter("benefits")
def export(user):
    preference = Preference.objects.filter(user=user).first()
    holds = Reservation.objects.filter(member=user).select_related("offer__business")
    return {
        "benefits_safe": bool(preference and preference.benefits_safe),
        "nominations": [
            {"nonprofit": row.partner.name, "state": row.state, "until": row.expires_at.isoformat()}
            for row in Nomination.objects.filter(member=user).select_related("partner")
        ],
        "units": [
            {
                "offer": hold.offer.title,
                "business": hold.offer.business.name,
                "kind": hold.offer.kind,
                "value": str(hold.offer.value_per_unit),
                "currency": hold.offer.currency,
                "state": hold.state,
                "held": hold.held_at.isoformat(),
                "claimed": hold.claimed_at.isoformat() if hold.claimed_at else None,
                "finished": hold.finished_at.isoformat() if hold.finished_at else None,
            }
            for hold in holds
        ],
    }
