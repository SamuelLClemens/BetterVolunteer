"""What the page of an approved business adds to the organisation page (slices BZ1, BZ2 and BZ3): its logo, banner, public contact, live pledge, tier and the links around them, the days and quests it sponsors, and for its own team the growth numbers, and company volunteering (`apps/company`). Each part shows only while its own switch is on; the page draws `None` for a nonprofit."""

from django.urls import reverse

from apps.company import page as company
from apps.giving import public as giving
from apps.orgs import metros
from apps.orgs import services as orgs
from apps.rewards import pledges
from apps.sponsors import sponsored

from . import config, pictures, report, tiers


def directory_link(business):
    """The directory's address for the business's metro, or "" while the directory is off."""
    if not config.settings().directory_enabled:
        return ""
    metro = metros.metro_of(business.country, business.city)
    return reverse("bizpage:directory") + (f"?metro={metro.id}" if metro else "")


def growth_report(business):
    """The business's growth numbers as the floor lets its team read them, or None while the switch is off (item 168)."""
    current = config.settings()
    if not current.growth_enabled:
        return None
    return report.of(business, current.growth_window_days)


def extras(business, role=None, user=None):
    """The parts of a business page that BZ1 and BZ3 add, or None for a nonprofit or a page that is not approved yet (only its team sees that one, with none of these). `role` is the viewer's role in this business, None for anyone else: only the team is given the growth numbers; `user` is the viewer, whom a sponsor is never shown if they are a minor or ad-free."""
    if business.kind != "business" or not business.is_approved:
        return None
    current = config.settings()
    pledge = pledges.current(business)
    live = pledge if pledge is not None and pledge.live else None
    logo, banner = pictures.logo_address(business), pictures.banner_address(business)
    return {
        "logo": logo,
        "banner": banner,
        "logo_key": business.logo.key if logo else "",
        "banner_key": business.banner.key if banner else "",
        "email": business.contact_email if current.contact_enabled else "",
        "phone": business.contact_phone if current.contact_enabled else "",
        "pledge": live,
        "tier": tiers.of(business) if live else None,
        "directory": directory_link(business),
        "metro": metros.metro_of(business.country, business.city),
        "growth": growth_report(business)
        if orgs.may_edit(role)
        else None,  # items 173b and 179b: owner and admin only (owner, 2026-12-04)
        "sponsored": sponsored.listing(business, user),
        "company": company.sections(business, role, user),
        "giving": giving.listing(business),
        "supports": giving.supports(business),
    }
