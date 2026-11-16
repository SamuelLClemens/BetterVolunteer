"""Demand insight (NP2 part 2): how many members near a nonprofit follow its causes or hold the skills its roles need. Counts only, never who; a count is shown only from the floor of people (data/volunteers.json, DRAFT, never under MIN_PEOPLE). "Near" is the nonprofit's launch metro (apps/orgs/metros.py), as the SU1 demand line counts it."""

from dataclasses import dataclass
from urllib.parse import parse_qs

from django.utils import timezone

from apps.events import causes
from apps.events.models import RoleSkill
from apps.nearme.models import OrgCause, SavedSearch
from apps.orgs import metros
from apps.profiles.models import MemberSkill

from . import config


@dataclass(frozen=True)
class Insight:
    metro: object  # an orgs.metros.Metro, or None when the city is in no launch area
    causes: tuple  # the causes the team chose (slugs, in the order it chose them)
    skills: tuple  # the skills its upcoming days ask for (keys of data/skills.json)
    floor: int
    followers: object  # an int, or None: under the floor, so never shown
    skilled: object  # an int, or None: under the floor, so never shown


def insight(org):
    """The counts for one nonprofit's team. Nothing is counted when its city is in no launch metro."""
    floor = config.settings().demand_min_people
    slugs = tuple(
        slug
        for slug in OrgCause.objects.filter(org=org).order_by("id").values_list("cause", flat=True)
        if causes.valid(slug)
    )
    skills = tuple(
        sorted(
            set(
                RoleSkill.objects.filter(
                    role__event__org=org,
                    role__event__status="published",
                    role__event__ends_at__gte=timezone.now(),
                ).values_list("skill", flat=True)
            )
        )
    )
    metro_id = metros.metro_id_of(org.country, org.city)
    if not metro_id:
        return Insight(None, slugs, skills, floor, None, None)
    metro = metros.get(metro_id, org.country)
    followers = _shown(_followers(org.country, metro_id, slugs), floor)
    skilled = _shown(_skilled(org.country, metro_id, skills), floor)
    return Insight(metro, slugs, skills, floor, followers, skilled)


def _shown(people, floor):
    """The count of people, or None while it is under the floor: no number under the floor leaves this module."""
    return len(people) if len(people) >= floor else None


def _followers(country, metro_id, slugs):
    """The members of this metro who saved a Find search for one of the causes (the Find page's cause filter)."""
    if not slugs:
        return set()
    wanted = set(slugs)
    rows = SavedSearch.objects.filter(
        country=country, stopped_at__isnull=True, user__is_active=True
    ).values_list("user_id", "query", "user__city")
    return {
        user_id
        for user_id, query, city in rows
        if metros.metro_id_of(country, city) == metro_id
        and wanted & set(parse_qs(query).get("cause", ()))
    }


def _skilled(country, metro_id, skills):
    """The members of this metro who declared one of the skills."""
    if not skills:
        return set()
    rows = MemberSkill.objects.filter(
        skill__in=skills, user__country=country, user__is_active=True
    ).values_list("user_id", "user__city")
    return {user_id for user_id, city in rows if metros.metro_id_of(country, city) == metro_id}
