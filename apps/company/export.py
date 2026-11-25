"""Part of "Download my data" (slice BZ2): the member's place on a company's volunteering team and whether their hours count. The work address is never kept, so it is not here."""

from apps.accounts import services as accounts

from .models import Employee


@accounts.exporter("company")
def export(user):
    place = Employee.objects.filter(member=user).select_related("business").first()
    if place is None:
        return None
    return {
        "business": place.business.name,
        "joined": place.joined_at.isoformat(),
        "hours_count_since": place.counting_since.isoformat() if place.counting_since else None,
    }
