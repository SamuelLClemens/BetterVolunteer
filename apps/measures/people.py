"""Measures that read the people and businesses of one country (docs/VISION.md section 14 and the business measures of section 13): Active members by the city they gave, claimed nonprofits, pledged businesses, last month's card scans and the repeat rate. Counts only, never a name or an address."""

from collections import Counter, defaultdict

from django.contrib.auth import get_user_model
from django.db.models import Sum

from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.orgs import metros
from apps.orgs.models import Organization
from apps.rewards.models import Pledge, Redemption

from . import places, rules, windows


def _tally(country, rows, city_field, claim_field):
    counts = Counter()
    for row in rows:
        counts[places.of_org(country, row[city_field], row[claim_field])] += 1
    return counts


def claimed_nonprofits(country):
    """Approved nonprofits per metro, now."""
    rows = (
        Organization.objects.filter(kind="nonprofit", status="approved", country=country)
        .order_by()
        .values("city", "registry_claim__official_city")
    )
    return _tally(country, rows, "city", "registry_claim__official_city")


def pledged_businesses(country):
    """Businesses per metro whose pledge has not ended, now."""
    rows = (
        Pledge.objects.filter(ended_at__isnull=True, org__status="approved", org__country=country)
        .order_by()
        .values("org__city", "org__registry_claim__official_city")
    )
    return _tally(country, rows, "org__city", "org__registry_claim__official_city")


def redemptions(country, win):
    """Card scans per metro of the pledged business, in the last full calendar month."""
    rows = (
        Redemption.objects.filter(
            pledge__org__country=country,
            created_at__gte=windows.at_midnight(win.month_start),
            created_at__lt=windows.at_midnight(win.month_end),
        )
        .order_by()
        .values("pledge__org__city", "pledge__org__registry_claim__official_city")
    )
    return _tally(
        country,
        rows,
        "pledge__org__city",
        "pledge__org__registry_claim__official_city",
    )


def repeat_redemptions(country, win):
    """Per metro, the members who scanned in the last 90 days: Ratio(those who scanned more than once, all who scanned)."""
    rows = (
        Redemption.objects.filter(
            pledge__org__country=country,
            user__isnull=False,
            created_at__gte=win.recent_start,
        )
        .order_by()
        .values("user_id", "pledge__org__city", "pledge__org__registry_claim__official_city")
    )
    scans = defaultdict(Counter)
    for row in rows:
        metro = places.of_org(
            country,
            row["pledge__org__city"],
            row["pledge__org__registry_claim__official_city"],
        )
        scans[metro][row["user_id"]] += 1
    return {
        metro: rules.Ratio(sum(1 for n in per_member.values() if n >= 2), len(per_member))
        for metro, per_member in scans.items()
    }


def active_members(country, win):
    """Members per metro of the city they gave, who have eight verified hours of this country in the Active window (levels, 365 days)."""
    totals = (
        HourEntry.objects.filter(
            status="verified", org__country=country, worked_on__gte=win.active_since
        )
        .order_by()
        .values("user_id")
        .annotate(total=Sum("minutes"))
        .filter(total__gte=levels.ACTIVE_MINUTES)
    )
    ids = [row["user_id"] for row in totals]
    if not ids:
        return Counter()
    cities = (
        get_user_model()
        .objects.filter(id__in=ids, country=country, is_active=True, is_staff=False)
        .exclude(city="")
        .values_list("city", flat=True)
    )
    counts = Counter()
    for city in cities:
        counts[metros.metro_id_of(country, city)] += 1
    return counts
