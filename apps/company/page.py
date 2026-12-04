"""What company volunteering adds to a business's public page (slice BZ2): a card that invites colleagues to join, the volunteer grant pledge, what the business's team volunteered as counts for anyone (only at 10 people or more), and for its own team the counts, challenges and paid volunteer time. Each part shows only while its own switch is on; the page draws `None` for no part."""

from apps.orgs import services as orgs

from . import config, counts, domains, grants, report, team


def join_card(business, user):
    """The invitation to join, or None when no domain is checked or the viewer is on another business's team."""
    names = domains.checked(business)
    if not names:
        return None
    place = team.place_of(user)
    if place is None:
        return {"state": "member" if user.is_authenticated else "visitor", "domains": names}
    if place.business_id == business.pk:
        return {"state": "joined", "domains": names}
    return None


def sections(business, role, user):
    """The parts for `business`'s page. `role` is the viewer's role in the business (None for anyone else): only the team gets the counts."""
    current = config.settings()
    if not current.any_on:
        return None
    found = {}
    numbers = None
    if current.team_enabled and orgs.may_edit(
        role
    ):  # owner and admin only (items 173b and 179b, owner 2026-12-04)
        numbers = counts.collect(business)
        found["team"] = report.build(numbers)
    if current.public_enabled:
        found["public"] = report.public(numbers or counts.headline(business))
    if current.grants_enabled:
        live = grants.current(business)
        if live is not None:
            found["grant"] = {"rate": grants.rate_text(live), "since": live.started_on}
    if current.join_enabled:
        found["join"] = join_card(business, user)
    found = {name: value for name, value in found.items() if value}
    return found or None
